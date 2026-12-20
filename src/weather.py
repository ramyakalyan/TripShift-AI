"""City-level daily guidance. Cache only successful public forecasts."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from time import time
from zoneinfo import ZoneInfo

import requests

CITIES = {"Vancouver": (49.2827, -123.1207, "America/Vancouver"),
          "Miami": (25.7617, -80.1918, "America/New_York")}
SOURCE = "https://api.open-meteo.com/v1/forecast"
FIELDS = ("temperature_2m_min", "temperature_2m_max", "precipitation_probability_max",
          "precipitation_sum", "snowfall_sum", "weather_code")
SCENARIOS = ("clear", "light rain", "heavy rain", "snow", "extreme heat", "cancellation")


def condition(code):
    for name, codes in [("clear", [0,1]), ("cloudy", [2,3]), ("fog", [45,48]),
                        ("light rain", [51,53,55,61,63,80]),
                        ("heavy rain", [65,81,82]), ("freezing rain", [56,57,66,67]),
                        ("snow", [71,73,75,77,85,86]), ("thunderstorm", [95,96,99])]:
        if code in codes:
            return name
    return "unknown"


def exposure(row):
    sky = condition(row["weather_code"])
    if sky in {"thunderstorm", "snow", "freezing rain", "unknown"}:
        return sky
    if (row["temperature_2m_max"] or -100) >= 35:
        return "extreme heat"
    if (row["precipitation_sum"] or 0) >= 10:
        return "heavy rain"
    return sky


@lru_cache(maxsize=32)
def _fetch(city, start, end, bucket):
    lat, lon, zone = CITIES[city]
    response = requests.get(SOURCE, params=dict(latitude=lat, longitude=lon,
        timezone=zone, start_date=start.isoformat(), end_date=end.isoformat(),
        daily=",".join(FIELDS)), timeout=8)
    response.raise_for_status()
    data = response.json()
    if data["timezone"] != zone:
        raise ValueError("Unexpected timezone")
    daily = data["daily"]
    fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
    days = {}
    for i, day in enumerate(daily["time"]):
        row = {k: daily[k][i] if k in daily else None for k in FIELDS}
        days[day] = dict(**row, date=day, condition=condition(row["weather_code"]),
                         scenario=exposure(row), mode="forecast", timezone=zone,
                         source=response.url, retrieved_at=fetched)
    return days


def forecast(profile):
    city = profile.destination
    zone = CITIES[city][2]
    today = datetime.now(ZoneInfo(zone)).date()
    start, end = max(today, profile.start), min(today+timedelta(days=15), profile.end)
    rows, error = {}, ""
    if start <= end:
        try:
            rows = _fetch(city, start, end, int(time()//1800))
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            error = "Forecast unavailable. Try simulation."
    days = {}
    for day in profile.dates:
        key = day.isoformat()
        reason = error or "Forecast data missing. Try simulation."
        if not start <= day <= end:
            reason = "Outside the 16-day forecast window. Try simulation."
        days[key] = dict(rows.get(key) or dict(date=key, mode="unavailable", scenario="unknown",
                         timezone=zone, source=SOURCE, retrieved_at=None, reason=reason))
    return days


def simulate(profile, scenario="clear", overrides=None):
    """Overrides use one-based trip days. A cancellation can target a specific period."""
    overrides = overrides or {}
    if any(i not in range(1, len(profile.dates)+1) for i in overrides):
        raise ValueError("Invalid disruption day")
    days = {}
    for i, day in enumerate(profile.dates, 1):
        choice = overrides.get(i, scenario)
        value, period = choice if isinstance(choice, tuple) else (choice, None)
        if value not in SCENARIOS or period not in (None, "morning", "afternoon", "evening"):
            raise ValueError("Invalid simulation")
        days[day.isoformat()] = dict(date=day.isoformat(), mode="simulation", scenario=value,
                                    period=period, timezone=CITIES[profile.destination][2])
    return days
