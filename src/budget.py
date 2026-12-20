"""Reviewed base admission schedules. If the corpus terms change, invalidate the rule."""
from decimal import Decimal

# Match both terms exactly before applying the corresponding visitor tariff.
TERMS = {
    "VAN02": ("35 non-BC residents, 29 BC residents", "Free through age 18"),
    "VAN03": ("24 (18+), GST included, online fee extra", "Up to six accompanied children 12 or younger free per adult for friends/family. Additional children and youth 13–18 pay 19."),
    "VAN24": ("26 (19–64)", "13 (6–18), free through 5"),
    "MIA05": ("26 general, 20 Florida residents with ID", "Under 12 months free. General rate 26, Florida resident rate 20 with ID."),
    "MIA07": ("18", "14 (7–18), free through 6"),
    "MIA08": ("30 (13+), tax included", "26 (3–12), free through 2, tax included"),
    "MIA30": ("15 (groups up to 9)", "8 (6–12), free under 6 (groups up to 9)"),
    "MIA22": ("Free", "Free"),
}


def admission(profile, row):
    if not row:
        return None
    if row["currency"] != profile.currency or row["destination"] != profile.destination:
        raise ValueError("Cross-destination pricing is unavailable")
    code = row["activity_id"]
    if TERMS.get(code) != (row["adult_price"], row["child_price"]):
        return None
    n, ages = profile.adults, profile.ages
    if code == "VAN02":
        return 35*n
    if code == "VAN03":
        return 24*n + 19*(len(ages)-min(6*n, sum(a <= 12 for a in ages)))
    if code == "VAN24":
        return 26*n + 13*sum(a >= 6 for a in ages)
    if code == "MIA05":
        return 26*(n+sum(a >= 1 for a in ages)) if ages else None
    if code == "MIA07":
        return 18*n + 14*sum(a >= 7 for a in ages)
    if code == "MIA08":
        return 30*n + sum(0 if a < 3 else 26 if a <= 12 else 30 for a in ages)
    if code == "MIA30" and n+len(ages) <= 9 and all(a <= 12 for a in ages):
        return 15*n + 8*sum(a >= 6 for a in ages)
    if code == "MIA22":
        return 0
    return None


def totals(profile, slots):
    costs = [s["price"] for s in slots]
    known = sum(v for v in costs if v is not None)
    missing = costs.count(None)
    return dict(currency=profile.currency, known=known, unknown_count=missing,
                total=None if missing else known,
                remaining=None if missing or profile.budget is None else profile.budget-Decimal(known),
                known_over_budget=profile.budget is not None and known > profile.budget)
