"""Small per-session state. Keep the compiled graph and retriever outside memory."""
from dataclasses import dataclass, field
import re
from decimal import Decimal
from src.budget import totals

from src.disruption import rescue, impact
from src.itinerary import Entry, ordered, resolve
from src.metadata_filters import normalize
from src.weather import simulate, forecast
from src.traveler_profile import TravelerProfile


@dataclass
class TripSession:
    profile: TravelerProfile | None = None
    days: dict = field(default_factory=dict)
    current: list = field(default_factory=list)
    previous: list = field(default_factory=list)
    turns: list = field(default_factory=list)
    report: dict | None = None
    focus: str | None = None

    def reset_conversation(self):
        self.turns.clear()
        self.previous.clear()
        self.focus = None

    def clear_preferences(self):
        self.reset_conversation()
        self.profile, self.report = None, None
        self.days, self.current = {}, []

    def new_trip(self, profile, days=None):
        self.clear_preferences()
        self.profile = profile
        self.days = days if days is not None else simulate(profile)

    def set_weather(self, mode, scenario="clear", overrides=None):
        if mode not in {"forecast", "simulation"}:
            raise ValueError("Choose forecast or simulation")
        self.days = forecast(self.profile) if mode == "forecast" else simulate(self.profile, scenario, overrides)
        self.report = None

    def plan(self, engine, graph=None, *, current=False, **options):
        entries = None
        if current and self.current:
            entries = [Entry(day=s["day"], period=s["period"], name=s["name"]) for s in self.current]
        result = rescue(self.profile, self.days, engine, graph, entries=entries, **options)
        self.current, self.report = result["revised"], result
        self.previous = [d["revised"] for d in result["decisions"] if d["action"] == "REPLACE"]
        self.focus = self.previous[0]["id"] if len(self.previous) == 1 else None
        return result

    def move(self, name):
        matches = [s for s in self.current if s["id"] and (s["id"] == name or normalize(s["name"]) == normalize(name))]
        if len(matches) != 1:
            return "Which scheduled activity should I move?"
        slot = matches[0]
        for i, day in enumerate(self.profile.dates, 1):
            if any(s["day"] == i and s["period"] == slot["period"] for s in self.current):
                continue
            other = dict(slot, day=i, date=day.isoformat())
            if impact(other, self.days)[0] == "suitable":
                self.current = ordered([other if s is slot else s for s in self.current])
                self.report = None
                self.focus = slot["id"]
                return f"Moved {slot['name']} to {day}, {slot['period']}. Confirm availability."
        return "No compatible free slot on another day."

    def compare(self, choices):
        if len(choices)<2:
            return "Which two activities would you like to compare?"
        prices = [s for s in choices if s.get("price") is not None]
        details = [f"{s['name']} · {self.profile.currency} {s['price']}" if s.get("price") is not None
                   else s["name"]+" · price unknown" for s in choices]
        if len(prices)<len(choices):
            verdict = "Some prices are unknown, so I can’t confirm the cheapest option."
        else:
            low = min(s["price"] for s in prices)
            names = [s["name"] for s in prices if s["price"]==low]
            verdict = ("The known costs are equal." if len(names)==len(prices)
                       else "Cheaper for your group · "+", ".join(names)+".")
        return verdict+" Estimated visitor admission before extra fees. "+" | ".join(details)

    def budget_check(self, amount, currency):
        p = self.profile
        if currency and currency.upper()!=p.currency:
            return f"Please provide the activity budget in {p.currency}. I can’t convert currencies."
        if not self.current:
            return "Add a trip itinerary first so I can check the activity total."
        costs = totals(p,self.current)
        msg = f"Known activity costs are {p.currency} {costs['known']} against your proposed {p.currency} {amount} limit. "
        if costs["known"]>=amount:
            return msg+"The current plan is not under that limit. Ask for lower-cost alternatives."
        if costs["unknown_count"]:
            return msg+f"{costs['unknown_count']} prices are missing, so I can’t confirm the full budget."
        return msg+"Estimated activity admission is under the limit, excluding any extra fees."

    def ask(self, question, engine, graph=None):
        if self.profile is None:
            return "Start a trip first."
        q = normalize(question)
        choices = [s for s in (self.previous or self.current)
                   if s.get("location")==self.profile.destination and s.get("currency")==self.profile.currency]
        for i, word in enumerate(("first", "second", "third")):
            if word in q.split() and len(choices) > i:
                self.focus = choices[i]["id"]
        if self.focus and ("that activity" in q or "that attraction" in q or "that one" in q):
            choices = [s for s in choices if s["id"] == self.focus] or choices
        limit = re.search(r"\b(?:under|below|less than)\s*(?:(cad|usd|eur|gbp)\s*)?\$?([\d,]+(?:\.\d+)?)",question,re.I)
        if "cheaper" in q and re.search(r"\b(which|compare|those|these|between)\b",q):
            reply = self.compare(choices)
        elif limit and re.search(r"\b(trip|itinerary|plan)\b",q):
            reply = self.budget_check(Decimal(limit[2].replace(",","")),limit[1])
        elif "rain" in q and ("what if" in q or "rains" in q):
            self.set_weather("simulation", "heavy rain")
            report = self.plan(engine, graph)
            reply = f"Simulated heavy rain across the trip. {report['metrics']['impacted']} stops need a change or review."
        elif ("replace" in q and "outdoor" in q) or "cheaper" in q:
            report = self.plan(engine, graph, current=True, cheaper="cheaper" in q, replace_outdoor="outdoor" in q)
            names = [s["name"] for s in self.previous]
            reply = ("Suggested changes — " + ", ".join(names) if names else "No qualifying alternative found.")
            if "cheaper" in q and report["costs"]["difference"] is None:
                reply += " Total savings cannot be verified."
        elif "free" in q and ("these" in q or "that" in q):
            free = [s["name"] for s in choices if s["price"] == 0]
            reply = ("Free for this party — " + ", ".join(free)) if free else "None confirmed free for the entire party."
            for s in choices:
                if s["price"] is not None and s["price"] > 0:
                    reply += f" {s['name']} is estimated at {s['currency']} {s['price']} for the party."
            if any(s["price"] is None for s in choices):
                reply += " Some prices are unknown."
        elif "six year" in q or "6 year" in q or (re.search(r"\b(best|better)\b",q) and re.search(r"\b(children|kids|child)\b",q)):
            details = []
            for slot in choices:
                row = engine.activities.get(slot["id"])
                if not row:
                    continue
                family = row["family_friendliness"]
                if family != "unknown":
                    details.append(f"{row['name']} — {family} ({row['source_url'].split(' | ')[0]})")
                else:
                    details.append(f"{row['name']} — age suitability unknown.")
            reply = ("Consider " + " ".join(details) if details else "No specific family amenities verified.")
            reply += " Confirm age suitability directly."
        elif "move" in q and ("activity" in q or "day" in q):
            named = next((s["id"] for s in self.current if normalize(s["name"]) in q), None)
            ref = named or self.focus or (choices[0]["id"] if len(choices) == 1 else None)
            reply = self.move(ref) if ref else "Which scheduled activity should I move?"
        elif graph is not None:
            # No chat log, dates or pasted itinerary sent. Resolve a single focused reference locally.
            focused = engine.activities.get(self.focus, {}).get("name")
            prompt = re.sub(r"\b(that activity|that attraction|it)\b", focused, question, flags=re.I) if focused else question
            if self.profile.destination.lower() not in prompt.lower():
                prompt += " in " + self.profile.destination
            if not focused and ("recommend" in q or "activities" in q):
                if self.profile.children:
                    prompt += " for children"
                if self.profile.preference != "either" and not re.search(r"\b(indoor|outdoor)", q):
                    prompt += " " + self.profile.preference
            response = graph.invoke({"question": prompt})["response"]
            reply = response["answer"]
            if not response["fallback"] or response.get("retrieval_only"):
                names = [a["name"] for a in response["recommended_activities"]]
                if response.get("retrieval_only"):
                    ids = {c["document_id"] for c in response["citations"]}
                    names = [h["metadata"]["name"] for h in response["retrieved_chunks"] if h["metadata"]["document_id"] in ids]
                self.previous = [resolve(self.profile, Entry(day=1, period="morning", name=name),
                                         engine.activities) for name in dict.fromkeys(names)]
                self.focus = self.previous[0]["id"] if len(self.previous) == 1 else None
        else:
            reply = "Select an activity or connect the question-answering graph."
        # Store travel context only, never a verbatim copy of free-form user messages.
        self.turns = (self.turns + [dict(destination=self.profile.destination,
                                       activities=[s["id"] for s in self.previous],
                                       focus=self.focus, weather=[d["scenario"] for d in self.days.values()])])[-8:]
        return reply


def session(state):
    """Pass st.session_state or another isolated dict-like container."""
    return state.setdefault("tripshift_session", TripSession())
