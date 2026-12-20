"""Deterministic slot planning over Phase 4 candidates. Only explanations use generation."""
from collections import Counter
from datetime import date

from src.budget import totals
from src.itinerary import Entry, ordered, resolve
from src.metadata_filters import Filters, tokens

HOLIDAYS = {(12, 25), (1, 1)}
CLOSED = {"VAN02": {1}, "MIA07": {1, 2}, "MIA30": {0, 1}, "MIA10": {1}}


def impact(slot, days):
    day = date.fromisoformat(slot["date"])
    key = day.month, day.day
    code = slot["id"]
    weather = days.get(slot["date"], {})
    scenario = weather.get("scenario", "unknown")
    if weather.get("period") and weather["period"] != slot["period"]:
        scenario = "clear"
    if not code:
        return "uncertain", "This activity has no verified local record."
    if key in HOLIDAYS:
        return "uncertain", "Holiday opening and access require direct confirmation."
    if day.weekday() in CLOSED.get(code, set()) or (
        code == "VAN04" and (key == (12, 26) or (day.month == 1 and day.weekday() == 0))
    ) or (code == "VAN24" and day.weekday() == 0 and (key >= (10, 15) or key <= (5, 15))):
        return "uncertain", "The regular schedule lists a closure."
    if ((code == "MIA30" and slot["period"] == "morning")
            or (slot["period"] == "afternoon" and key in {(12, 24), (12, 31)})
            or slot["period"] == "evening"):
        return "uncertain", "Verify this time window before scheduling."
    if scenario == "unknown":
        return "uncertain", weather.get("reason", "Weather information is missing.")
    if scenario == "cancellation":
        return "affected", "The original activity is cancelled for this slot."
    if scenario in {"clear", "cloudy"} or slot["setting"] == "indoor":
        return "suitable", f"The {slot['setting']} plan has no identified conflict with {scenario}."
    if slot["setting"] == "mixed" or scenario in {"light rain", "fog"}:
        return "uncertain", f"Check exposed sections and access during {scenario}."
    return "affected", f"The outdoor visit is exposed to {scenario}."


def compatible(profile, slot):
    if slot["id"] == "MIA05" and not profile.children:
        return False
    if profile.accessibility:
        description = slot["access"].lower()
        if "lacks" in description or not all(p.lower() in description for p in profile.accessibility):
            return False
    return True


def candidates(profile, engine):
    """Use one hybrid search for sheltered alternatives per rescue."""
    query = f"Indoor activities in {profile.destination}"
    result = engine.search(query, Filters(destination=profile.destination, setting="indoor",
                                          family=bool(profile.children)), top_k=10)
    return list(dict.fromkeys(hit["metadata"]["activity_id"] for hit in result["results"]))


def options(profile, engine, slot, ids, occupied_names, known_other, cheaper):
    choices = []
    for index, code in enumerate(ids):
        if code in occupied_names:
            continue
        row = engine.activities[code]
        if row["destination"] != profile.destination or row["setting"] != "indoor":
            continue
        alt = resolve(profile, Entry(day=slot["day"], period=slot["period"], name=code), engine.activities)
        neutral = {slot["date"]: {"scenario": "clear"}}
        if impact(alt, neutral)[0] != "suitable" or not compatible(profile, alt):
            continue
        price = alt["price"]
        if price is not None and profile.budget is not None and known_other+price > profile.budget:
            continue
        if cheaper and (price is None or (slot["price"] is not None and price >= slot["price"])):
            continue
        words = set(tokens(row["description"]+" "+row["category"]))
        interest = sum(bool(set(tokens(i)) & words) for i in profile.interests)
        family = profile.children and row["family_friendliness"] != "unknown"
        priority = (price is None and profile.budget is not None,
                    price if cheaper else 0, -int(bool(family)), -interest, index)
        choices.append((priority, alt))
    return [s for _, s in sorted(choices)]


def readiness(resolved, count):
    return {"resolved": resolved, "total": count,
            "percent": round(100*resolved/count, 1) if count else None}


def rescue(profile, days, engine, graph=None, *, entries=None, replace_outdoor=False, cheaper=False):
    plan = profile.original if entries is None else entries
    slots = ordered([resolve(profile, e, engine.activities) for e in plan])
    reserved = {(s["date"], s["period"]) for s in slots}
    used = {s["id"] for s in slots}
    offered, decisions, revised = set(), [], []
    candidate_ids = None
    known = totals(profile, slots)["known"]
    for slot in slots:
        level, why = impact(slot, days)
        if not compatible(profile, slot):
            level, why = "uncertain", "Entry rules or requested accessibility need verification."
        elif (profile.budget is not None and known > profile.budget and slot["price"]
              and level == "suitable" and not cheaper):
            level, why = "uncertain", "Known party admissions exceed the trip budget. Review this paid stop."
        if replace_outdoor and slot["setting"] == "outdoor" and level != "uncertain":
            level, why = "affected", "An indoor substitute was requested."
        save = cheaper and slot["price"] != 0 and level == "suitable"
        action = "KEEP" if level == "suitable" else "REVIEW"
        chosen, alternatives, explanation = slot, [], None
        if level == "affected" and not replace_outdoor and not cheaper and profile.preference != "indoor":
            for new_day in sorted(profile.dates, key=lambda d: abs((d-date.fromisoformat(slot["date"])).days)):
                key = new_day.isoformat(), slot["period"]
                if key in reserved:
                    continue
                move = dict(slot, date=key[0], day=(new_day-profile.start).days+1)
                if impact(move, days)[0] == "suitable":
                    chosen, action = move, "MOVE"
                    reserved.add(key)
                    why += " The same period is free on a suitable day."
                    break
        if (level == "affected" and action != "MOVE") or save:
            if candidate_ids is None:
                candidate_ids = candidates(profile, engine)
            others = known - (slot["price"] or 0)
            alternatives = options(profile, engine, slot, candidate_ids, used, others, cheaper)
            offered.update(a["id"] for a in alternatives)
            if alternatives:
                chosen = alternatives[0]
                action = "REPLACE"
                used.add(chosen["id"])
                known = others + (chosen["price"] or 0)
                why += " This indoor option avoids the original conflict." if not save else " A priced alternative was requested."
                description = engine.activities[chosen["id"]]["description"]
                why += " " + description
                if graph is not None:
                    party = " for a family with children" if profile.children else ""
                    scenario = days[slot["date"]]["scenario"]
                    condition = f" during {scenario}" if scenario in {"light rain","heavy rain","snow","extreme heat"} else ""
                    query = f"Tell me about {chosen['name']} as an indoor option{party}{condition}."
                    response = graph.invoke({"question": query})["response"]
                    if not response["fallback"] and response["citations"] and all(
                            c["source_url"] in chosen["sources"] for c in response["citations"]):
                        explanation = response["answer"]
            else:
                why += " No verified alternative met the constraints."
        uncertainty = ["Confirm hours, availability and local conditions."]
        if action == "REPLACE" and graph is not None and not explanation:
            uncertainty.append("Generated explanation unavailable. Showing the local evidence.")
        if chosen["price"] is None:
            uncertainty.append("Complete party admission unknown.")
        if profile.children:
            uncertainty.append("Confirm suitability for the children's ages.")
        if profile.preference != "either" and profile.preference != chosen["setting"]:
            uncertainty.append("Setting differs from preference.")
        delta = None
        if chosen["price"] is not None and slot["price"] is not None:
            delta = chosen["price"] - slot["price"]
        decisions.append(dict(original=slot, revised=chosen, impact=level, action=action, reason=why,
                              explanation=explanation, uncertainty=uncertainty, difference=delta,
                              alternatives=alternatives))
        revised.append(chosen)
    counts = Counter(d["action"] for d in decisions)
    n = len(slots)
    before, after = totals(profile, slots), totals(profile, revised)
    delta = None if None in (before["total"], after["total"]) else after["total"]-before["total"]
    return dict(original=slots, revised=ordered(revised), decisions=decisions, weather=days,
                party=dict(destination=profile.destination, adults=profile.adults, ages=profile.ages),
                costs=dict(original=before, revised=after, difference=delta, budget=profile.budget),
                metrics=dict(planned=n, impacted=sum(d["impact"] != "suitable" for d in decisions),
                             retained=counts["KEEP"], rescheduled=counts["MOVE"], replaced=counts["REPLACE"],
                             review=counts["REVIEW"], alternatives=len(offered),
                             before=readiness(sum(d["impact"] == "suitable" for d in decisions), n),
                             after=readiness(n-counts["REVIEW"], n)))
