"""Convert anonymous plans and catalog selections to scheduled activities."""
import re
from datetime import date
from src.budget import admission
from src.metadata_filters import normalize
from src.traveler_profile import Entry

PERIODS = ("morning", "afternoon", "evening")


def paste(text, start=None):
    """One line per stop: Day 1 | morning | Name, or ISO date followed by period and name."""
    entries = []
    for line in text.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*(?:day\s*)?(\d{4}-\d\d-\d\d|\d+)[\s|,:-]+(morning|afternoon|evening)[\s|,:-]+(.+)", line, re.I)
        if not match:
            raise ValueError("Use one line per activity: Day 1 | morning | Attraction")
        day, period, name = match.groups()
        if "-" in day:
            if not start:
                raise ValueError("Include the trip start date for ISO dates")
            day = (date.fromisoformat(day)-start).days+1
        entries.append(Entry(day=int(day), period=period.lower(), name=name.strip()))
    return tuple(entries)


def resolve(profile, entry, catalog):
    row = next((r for r in catalog.values() if r["destination"] == profile.destination
                and (normalize(r["name"]) == normalize(entry.name) or r["activity_id"] == entry.name)), {})
    return dict(day=entry.day, date=profile.dates[entry.day-1].isoformat(), period=entry.period,
                name=row.get("name", entry.name), location=row.get("destination", "unknown"),
                id=row.get("activity_id"), setting=row.get("setting", "unknown"),
                weather_sensitivity=row.get("weather_suitability", "unknown"),
                price=admission(profile, row), currency=profile.currency,
                sources=row["source_url"].split(" | ") if row else [],
                hours=row.get("opening_hours", "unknown"), access=row.get("accessibility", "unknown"))


def ordered(slots):
    return sorted(slots, key=lambda s: (s["day"], PERIODS.index(s["period"])))
