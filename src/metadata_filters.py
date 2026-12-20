"""Query interpretation and shared constraints for the small travel corpus."""
from dataclasses import dataclass
import re
import unicodedata
from math import isfinite

CITIES = {"vancouver": "Vancouver", "miami": "Miami"}
CURRENCY = {"Vancouver": "CAD", "Miami": "USD"}
STOP = set("""a an and are as at available about can could do during for from have i in is it
me my of on or please recommend see should suitable tell the there to visit visiting
want what where which with would you activities activity things places tomorrow
vancouver miami canada usa""".split())
FORMS = dict(kids="child", kid="child", children="child", families="family",
             animals="animal", prices="price", museums="museum", indoors="indoor",
             outdoors="outdoor", galleries="gallery", parks="park", beaches="beach",
             rainy="rain", exhibits="exhibit", tickets="ticket")


def normalize(text):
    text = text.casefold().replace("’", "'").replace("'s", "")
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def tokens(text):
    return [FORMS.get(w, w) for w in normalize(text).split() if w not in STOP]


@dataclass(frozen=True)
class Filters:
    destination: str | None = None
    category: str | None = None
    setting: str | None = None
    family: bool = False
    weather: str | None = None
    budget: float | None = None
    currency: str | None = None


def fallback(code, missing):
    return {"status": "insufficient_evidence", "reason": code, "missing": missing}


def interpret(query, filters, names):
    q = normalize(query)
    words = set(q.split())
    named = [name for name in names if f" {normalize(name)} " in f" {q} "]
    name = max(named, key=len, default=None)
    cities = {CITIES[c] for c in words & CITIES.keys()}
    if name:
        cities.add(names[name])
    if filters.destination:
        cities.add(CITIES.get(filters.destination.casefold(), filters.destination))
    # Avoid treating the "in" inside an attraction name as a requested city.
    rest = q.replace(normalize(name), "") if name else q
    locations = re.findall(r"\b(?:in|near|visiting|around|to visit|travel to|trip to)\s+(\w+)", rest)
    non_places = set("the a an winter spring summer fall autumn rain heavy bad storm hot cold any june july august december january february march april may september october november".split())
    unknown = [c for c in locations if c not in non_places and c not in CITIES]
    if (unknown or len(cities) > 1 or cities - CURRENCY.keys()
            or words & {"paris", "tokyo", "london", "toronto", "seattle", "orlando"}):
        return None, fallback("unsupported_destination", "Specify one supported destination, Vancouver or Miami.")
    city = next(iter(cities), None)
    if not q or re.search(r"\b(stock|python|equation|president|capital|code|politics|password|recipe)\b", q):
        return None, fallback("unrelated", "Only travel attraction questions are covered.")
    if re.search(r"\b(hotels?|flights?|skiing|skydive|skydiving|bungee|surfing|nightclubs?|safari|scuba|whale watching|swim with|horseback|snowboarding|restaurants?|forecast)\b", q):
        return None, fallback("undocumented_activity", "The requested service or activity is not documented.")
    terms = set(tokens(q))
    family = filters.family or bool(terms & {"family", "child", "toddler", "olds", "old"})
    weather = normalize(filters.weather or "")
    if not weather:
        weather = next((w for w in ("storm", "rain", "winter", "heat", "snow", "hurricane") if w in terms), "")
    if weather and weather not in {"storm","rain","winter","heat","snow","hurricane","dry","mild","sunny","heavy rain","hot","rainy","cold"}:
        return None, fallback("weather_unknown", "No weather suitability rule for that condition.")
    indoor = "indoor" in terms or weather in {"rain","heavy rain","rainy","heat","hot","storm","snow","hurricane","cold"}
    # The setting being replaced is not a hard destination for the new stop.
    if indoor and "outdoor" in terms and re.search(r"\b(alternatives? to|replace|instead of|avoid|swap)\b", q):
        terms.discard("outdoor")
    price = bool(terms & {"cost","price","pricing","admission","fee","fees","much","ticket","free"})
    budget = filters.budget
    match = re.search(r"\b(under|below|up to|at most|budget of|less than)\s*(?:cad|usd|\$)?\s*(\d+(?:\.\d+)?)", query, re.I)
    if match and budget is None:
        budget = float(match[2])
    if "free" in terms and budget is None:
        budget = 0
    currencies = {w.upper() for w in words & {"usd","cad","eur","gbp"}}
    if filters.currency:
        currencies.add(filters.currency.upper())
    if len(currencies) > 1 or (city and currencies and CURRENCY[city] not in currencies):
        return None, fallback("currency_mismatch", "Use the destination currency. No conversion is available.")
    currency = next(iter(currencies), CURRENCY.get(city))
    if budget is not None:
        if currency not in CURRENCY.values() or not isfinite(budget) or budget < 0:
            return None, fallback("budget_unclear", "Provide a nonnegative adult admission limit and CAD or USD.")
        if terms & {"child", "family", "group", "total"}:
            return None, fallback("budget_unclear", "Only individual adult base admission can be compared.")
    topic = terms & {"marine","science","aquarium","art","garden","zoo","beach","park","museum","animal"}
    if "ocean" in terms and terms & {"life","animal","creature","creatures"}:
        topic.add("marine")
    if "marine" in topic:
        topic = {"marine"}
    if not (name or topic or family or price or indoor or filters.category or filters.setting
            or budget is not None or terms & {"outdoor","indoor","tropical","bird","wildlife","sculpture","history","fish","playground","gallery","waterfront","education","interactive","seawall","maze","painting","exhibit","plants","accessible","wheelchair","nature","dinosaurs"}
            or words & {"activities","attractions","visit","places","things"} or (city and "do" in words)):
        return None, fallback("unrelated", "No recognizable travel attraction request.")
    return dict(city=city, name=name, family=family, weather=weather, indoor=indoor,
                child_price=bool(terms & {"child", "youth", "infant", "toddler"}),
                adult_price="adult" in terms,
                setting=filters.setting or ("outdoor" if "outdoor" in terms else None),
                category=filters.category, topic=topic, price=price, budget=budget,
                strict=bool(match and match[1].lower() in {"under","below","less than"}),
                currency=currency, terms=terms), None


def price_status(activity, intent):
    if intent["budget"] is None:
        return "not_requested"
    price = activity["adult_price"]
    if price == "Free":
        amount = 0
    elif re.match(r"^\d+(?:\.\d+)?(?:$| general| \()", price):
        amount = float(price.split()[0])
    else:
        return "unverified"
    fits = amount < intent["budget"] if intent["strict"] else amount <= intent["budget"]
    return "within_base_price" if fits else "over_budget"


def eligible(meta, activity, intent):
    # Only explicit constraints and definite conflicts exclude candidates.
    for key, value in (("destination", intent["city"]), ("category", intent["category"]),
                       ("setting", intent["setting"]), ("currency", intent["currency"])):
        if value and meta[key].casefold() != value.casefold():
            return False
    if intent["indoor"] and meta["setting"] == "outdoor":
        return False
    return price_status(activity, intent) != "over_budget"


def preferences(meta, activity, intent):
    setting = meta["setting"]
    family = activity["family_friendliness"] != "unknown"
    price = price_status(activity, intent)
    tier = 0
    if intent["indoor"] or intent["weather"] == "winter":
        tier += {"indoor": 2, "mixed": 1}.get(setting, 0)
    elif intent["weather"] in {"dry","mild","sunny"}:
        tier += int(setting in {"outdoor", "mixed"})
    if intent["family"]:
        tier += 2 if family else int(activity["child_price"] != "unknown")
    return tier, dict(family_evidence=activity["family_friendliness"],
                      weather_inference=activity["weather_suitability"], budget_status=price,
                      adult_price=activity["adult_price"], child_price=activity["child_price"],
                      supporting_document_ids=activity["document_id"].split(" | "),
                      supporting_urls=activity["source_url"].split(" | "))
