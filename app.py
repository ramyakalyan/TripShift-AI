import streamlit as st
from src.memory import session
from src.ui import theme
from src.ui.landing import landing, navigation, footer

st.set_page_config(page_title="TripShift AI", layout="wide", initial_sidebar_state="collapsed")
theme.apply()
state = st.session_state
state.setdefault("page", "Home")
state.setdefault("thread", [])
state.setdefault("rev", 0)
trip = session(state)
navigation(trip)
try:
    if state.page == "Plan":
        from src.ui.planner import planner
        planner(trip)
    elif state.page == "Behind the AI":
        from src.ui.evidence import behind
        behind()
    elif state.page == "Ask TripShift":
        from src.ui.chat import chat
        chat(trip)
    elif state.page in ("Home", "Samples") or trip.profile is None:
        landing(trip)
    else:
        from src.ui.trip import dashboard, rescue_page
        (dashboard if state.page == "My Trip" else rescue_page)(trip)
except Exception:
    if state.get("_test_raise"):
        raise
    st.error("We couldn’t load this view. Check the local travel index and try again.")
footer()
