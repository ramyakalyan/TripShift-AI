"""Shared native controls and escaped display fragments."""
import csv
import json
from datetime import date
from html import escape
import streamlit as st
from src.ui.theme import ROOT

S = st.session_state
PATHS = {
"pin":"M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
"plan":"M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16",
"adapt":"M3 7h11q6 0 6-4m-4 1 4-1 1 4M3 12h8q4 0 4 4t-6 3M3 17h3",
"explore":"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M17 7l-3 7-7 3 3-7z",
"cloud":"M6 18a4 4 0 0 1-1-8 7 7 0 0 1 13 0 4 4 0 0 1 0 8z",
"rain":"M5 15a4 4 0 0 1 0-8 7 7 0 0 1 13 0 4 4 0 0 1 1 8M9 14l-2 6m7-6-3 8m7-5-1 3",
"sun":"M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2",
"snow":"M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M4 10l4-1-1-4m10 14-1-4 4-1M4 14l4 1-1 4M17 5l-1 4 4 1",
"wallet":"M21 8H5a2 2 0 0 1 0-4h13v4M3 6v12q0 2 2 2h16V8m0 4h-6v4h6",
"KEEP":"M4 12l5 5L20 6","REPLACE":"M4 7h16l-4-4M20 17H4l4 4",
"MOVE":"M3 12h17M13 5l7 7-7 7","REVIEW":"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 11v5M12 7v.5",
"heat":"M9 14V5a3 3 0 1 1 6 0v9a5 5 0 1 1-6 0M12 17V9M18 5h3m-3 4h2",
"cancel":"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M6 6l12 12"
}


def e(text):
    return escape(str(text))


def icon(key, size=20):
    return f'<span class="tripicon {key}-icon" aria-hidden="true" style="width:{size}px;height:{size}px"></span>'


def section(title):
    st.html(f'<div class="section" role="heading" aria-level="2">{e(title)}</div>')


def heading(title, subtitle):
    st.html(f'<div class="pageTitle" role="heading" aria-level="2">{e(title)}</div><div class="sub">{e(subtitle)}</div>')


def note(message, warn=False):
    st.html(f'<div class="note {"warn" if warn else ""}">{icon("REVIEW" if warn else "KEEP",22)}<span>{e(message)}</span></div>')


def stats(items):
    cards = ""
    for key, title, value, desc, *progress in items:
        bar = f'<div class="progress"><div style="width:{float(progress[0])}%"></div></div>' if progress else ""
        cards += f'<div class="stat"><div class="stathead">{icon(key)}{e(title)}</div><strong>{e(value)}</strong><div class="small">{e(desc)}</div>{bar}</div>'
    st.html(f'<div class="stats">{cards}</div>')


def dates(p):
    return f"{p.start:%b %d} – {p.end:%b %d, %Y} · {p.adults+p.children} traveler{'s' if p.adults+p.children != 1 else ''} · {len(p.dates)} days"


def daytext(s):
    return date.fromisoformat(s).strftime("%a, %b %d")


def money(n, currency):
    return f"{currency} {n:,.2f}" if n is not None else "Unknown"


@st.cache_data
def catalog():
    root = ROOT/"data/processed"
    with (root/"activities.csv").open(encoding="utf-8-sig") as f:
        rows = {r["activity_id"]:r for r in csv.DictReader(f)}
    return rows, json.loads((root/"travel_documents.json").read_text("utf8"))


@st.cache_resource(show_spinner=False)
def engine():
    from src.retrieval import Retriever
    return Retriever()


@st.cache_resource(show_spinner=False)
def graph():
    from src.graph import build_graph
    return build_graph(engine())


def go(page):
    S.page = page


def navigate(label, page, key, primary=False, **kwargs):
    st.button(label, key=key, type="primary" if primary else "secondary",
              on_click=go, args=(page,), **kwargs)


def clear_results():
    S.thread = []
    S.pop("explore", None)
    S.pop("last_graph", None)
    S.pop("rescue_visible", None)
    S.rev = S.get("rev", 0)+1


def start(trip):
    trip.clear_preferences()
    clear_results()
    S.pop("draft", None)
    go("Plan")


def begin(trip, profile, days):
    # Load and assess before replacing an existing session.
    from src.memory import TripSession
    candidate = TripSession()
    candidate.new_trip(profile, days)
    with st.spinner("Checking your itinerary and finding alternatives…"):
        candidate.plan(engine())
    clear_results()
    S.tripshift_session = candidate
    S.pop("draft", None)
    go("My Trip")
    st.rerun()
