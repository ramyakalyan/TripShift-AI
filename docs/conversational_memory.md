# Anonymous session memory

Keep one TripSession per browser session. A separate mapping creates a separate
trip. In Streamlit use session(st.session_state). Never put the trip itself in a
shared resource cache. The retriever and compiled graph can be reused.

```python
from src.memory import session
from src.retrieval import Retriever
from src.graph import build_graph
from src.sample_trips import sample
from src.export import export_html

engine = Retriever()
graph = build_graph(engine)
state = {}  # replace with st.session_state in the UI phase
trip = session(state)
title, profile, days = sample("Vancouver")
trip.new_trip(profile, days)
report = trip.plan(engine)  # supply graph as second argument for optional generation
print(trip.ask("Which of these attractions are free?", engine))
html_bytes = export_html(title, report)
```

## Enter a trip

The profile needs a supported destination and matching currency. Use one adult
for solo travel, two for couples and the actual adult count for friends.
Children count is derived from ages. Use only anonymous activity labels.

```python
from src.itinerary import paste
from src.traveler_profile import Entry, TravelerProfile

stops = paste("Day 1 | morning | Stanley Park\nDay 2 | afternoon | Science World")
stops += (Entry(day=3, period="morning", name="VAN03"),)
profile = TravelerProfile(destination="Vancouver", start="2027-01-11", end="2027-01-13",
    adults=2, ages=(), currency="CAD", budget=250, interests=("nature", "art"),
    preference="either", accessibility=(), original=stops)
trip.new_trip(profile)
trip.set_weather("simulation", "clear", {1: "snow"})
report = trip.plan(engine)
```

Names match by normalized full venue name or catalog activity ID. Paste one
activity per line. ISO dates are accepted if paste receives a start date object.
Morning, afternoon and evening are supported. Invalid dates or colliding slots
raise a validation error. Unknown labels stay unverified. Never paste contact
information, confirmation numbers or names. The app does not require identity data.

## Follow-ups

The active profile, current itinerary, selected conditions, most recent suggestions,
focused venue and last eight context snapshots live in memory. No chat transcript is
written to disk. Context snapshots contain destination, venue IDs and scenarios.
The session keeps unknown user-entered activity labels until cleared. Exporting
a report intentionally includes the supplied itinerary labels.

Rain simulates heavy rain on every original trip day. Cheaper and outdoor
replacement requests operate on the current itinerary. “These” uses the latest
recommendations or the current schedule. Free means the entire party. Age
comparisons surface family evidence without guaranteeing suitability. A unique
focused activity can be moved, otherwise the user must identify one. Manual
moves invalidate the old report. Use trip.plan(engine, current=True) to assess
the updated schedule, or trip.plan(engine) to start from the original again.

For other questions pass graph to trip.ask. Only the current question and selected
context go to Phase 5. This rule-based resolver cannot interpret arbitrary dialogue.
Use reset_conversation() to forget references and history but retain trip details.
clear_preferences() clears the entire trip. new_trip(profile, days) replaces it.
