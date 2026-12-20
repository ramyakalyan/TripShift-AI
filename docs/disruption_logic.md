# Rescue My Trip

Use ` .\.venv\Scripts\python.exe -m src.export ` from the project root for the
two reproducible simulations. The script opens the existing local index and
writes [Vancouver](vancouver_rescue.html) and [Miami](miami_rescue.html).
It makes no generation or weather requests. Pass the bytes returned by
export_html to a future Streamlit download button with MIME type text/html.

## Conditions

Each day in the weather dictionary uses a local ISO date. Call
`trip.set_weather("forecast")` or
`trip.set_weather("simulation", "clear", {2: "heavy rain", 4: ("cancellation", "morning")})`.
Replan after switching. Simulation replaces the previous scenario and defaults
unspecified dates to the selected trip-wide condition. A period exception applies
only to its slot. Other periods of that date are treated as clear. Simulated days
do not contain measured temperatures, forecasts or fabricated issue times.

[Open-Meteo](https://open-meteo.com/en/docs) daily forecasts use approximate city
centres in America/Vancouver and America/New_York. Only today through local day
15 ahead can be requested. Out-of-range and failed dates are marked unavailable
with a simulation prompt. Cache successful responses by city, date range and
30-minute clock interval. Each forecast carries its URL, UTC lookup time, local
date, timezone, min/max Celsius, maximum precipitation probability in percent,
precipitation in millimetres, snowfall in centimetres and WMO weather code.
Missing fields remain unknown. A daily code summarizes a day, not a specific time.

Rain codes are grouped for planning. Codes 65, 81 and 82, or at least 10 mm of
daily precipitation, trigger heavy rain. A daily high of 35 °C or above triggers
extreme heat. Snow, thunderstorms and freezing rain take priority. These are
application heuristics, not official warnings. No safety assessment is provided.

## Decisions

- **KEEP** means no identified planning conflict. Indoor activities generally stay
  on the plan. Conditions outside the venue can still affect transit and operation.
- **MOVE** finds the nearest compatible day in the same period, preferring the
  earlier day on ties. Reserve every original slot and each new move. Vacated slots
  are deliberately not reused in the same pass. Indoor preference can favor replacing.
- **REPLACE** searches the existing hybrid retriever for indoor options in that
  destination. Remove original destinations already scheduled, earlier replacements,
  incompatible entry rules and known budget conflicts. Consider family features,
  accessibility wording, interest matches, known costs and retrieval order. A
  missing price can remain a possibility with a warning. An explicit cheaper
  request requires a priced candidate and compares prices where possible.
- **REVIEW** leaves the original visible and provisional. Causes include missing
  weather, unknown venues, mixed exposure, outdoor light rain, fog, possible
  closure, unresolved access needs, or no alternative. Evening plans require review.

The schedule uses three broad slots and common closures in the reviewed snapshot.
It holds Dec 25 and Jan 1 for review and treats Dec 24 and 31 afternoons
conservatively. Other holiday exceptions, transfers, queues, travel time, ticket
availability and refund policies are outside this calculation. No opening
on any specific date is guaranteed. A review item is included in estimated
itinerary costs until removed. Update weekday rules when refreshing the corpus.

Trip readiness = 100 × resolved stops / planned stops. Before uses initially
suitable stops. After uses KEEP, MOVE and REPLACE. Empty plans have no percentage.
Impacted counts affected and uncertain originals. Alternatives count distinct
eligible catalog IDs considered for replacement, not places with confirmed tickets.
Readiness is a scheduling indicator, not a forecast, safety score or guarantee.

Python controls the itinerary. For optional explanation, call
`trip.plan(engine, graph)` with a compiled Phase 5 graph. This can make one
generation request per replacement. Only answers with citations pointing to the
chosen venue are retained. On fallback the deterministic reason, verified venue
description and links remain available. The portable report uses local reasons
and links even if generated prose is unavailable.
