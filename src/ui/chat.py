from src.ui.components import S, st, e, heading, icon, dates, navigate, start, engine, catalog
from src.metadata_filters import normalize

SUGGESTIONS = ["What can we do if it rains?", "Find lower-cost alternatives.",
               "Which activities are best for children?", "Can we move outdoor activities to another day?",
               "Show me indoor experiences."]


class Trace:
    """Capture a single graph invocation, never another session's output."""
    def __init__(self, backend):
        self.backend = backend
        self.names = backend.names
        self.retrieved = None
        self.response = None

    def search(self, query):
        self.retrieved = self.backend.search(query)
        return self.retrieved

    def invoke(self, request):
        from src.graph import build_graph
        result = build_graph(self).invoke(request)
        self.response = result["response"]
        return result


def sources(docs):
    with st.expander("View supporting sources"):
        if not docs:
            st.caption("This reply uses your session or a coverage limit. No external facts were cited.")
        for d in docs:
            st.markdown(f"**{d['name']}** · [{d['title']}]({d['source_url']})")
            st.caption(d["description"])


def answer(question, trip):
    backend = engine()
    trace = Trace(backend)
    q = normalize(question)
    _, docs = catalog()
    reply, selected = "", []
    if not trip.profile:
        reply = trace.invoke({"question":question})["response"]["answer"]
    elif q == normalize(SUGGESTIONS[3]):
        moves = [d for d in (trip.report or {}).get("decisions",[]) if d["action"]=="MOVE" and d["original"]["setting"]=="outdoor"]
        if moves:
            reply = "Your revised plan moves these outdoor stops.\n\n" + "\n\n".join(
                f"**{d['revised']['name']}** · {d['revised']['date']}, {d['revised']['period']}" for d in moves)
            selected = [d["revised"]["id"] for d in moves]
        else:
            reply = "There are no proposed outdoor moves. Name a scheduled activity and ask me to move it to another day."
    elif ("cheaper" in q and not any(w in q.split() for w in ("which","compare","those","these","between"))) or "lower cost" in q or ("rain" in q and ("what if" in q or "rains" in q)) or ("replace" in q and "outdoor" in q):
        reply = trip.ask("Can you make it cheaper?" if "lower cost" in q else question,backend)
        selected = [s["id"] for s in trip.previous]
        if "rain" in q and trip.previous:
            reply += " Indoor alternatives include " + ", ".join(s["name"] for s in trip.previous) + "."
        S.rescue_visible = True
        S.rev += 1
    else:
        question_for_memory = ("Show me indoor activities" if question==SUGGESTIONS[-1] else question)
        reply = trip.ask(question_for_memory,backend,trace)
        if not trace.response:
            selected = [s["id"] for s in (trip.previous or trip.current) if s["id"] and s["name"] in reply]
    response = trace.response
    if response is not None:
        S.last_graph = dict(query=response["question"], retrieval=trace.retrieved, response=response)
        S.explore = S.last_graph
        ids = [c["document_id"] for c in response["citations"]]
        documents = [d for d in docs if d["document_id"] in ids]
    else:
        documents = [d for d in docs if d["activity_id"] in selected]
    return reply,documents


def chat(trip):
    with st.container(key="chatbody"):
        heading("Ask TripShift","Personalized answers for your trip, backed by travel information you can explore.")
        if trip.profile:
            modes = list(dict.fromkeys(d["mode"] for d in trip.days.values()))
            kinds = list(dict.fromkeys(d["scenario"] for d in trip.days.values()))
            st.html(f'<div class="note">{icon("pin")}<span><b>{trip.profile.destination}</b> · {dates(trip.profile)}<br>{e(", ".join(modes).title())} · {e(", ".join(kinds))}</span></div>')
        else:
            st.caption("Explore Vancouver or Miami. Start a trip to save an itinerary and use follow-ups.")
        with st.container(horizontal=True,gap="xsmall"):
            if st.button("Clear conversation",icon=":material/refresh:"):
                S.thread = []
                S.pop("last_graph",None)
                S.pop("explore",None)
                trip.reset_conversation()
            st.button("Start a new trip",on_click=start,args=(trip,),key="chatNew")
            if trip.profile:
                navigate("View my plan","My Trip","chatDash")
        for q,reply,docs in S.thread:
            st.html(f'<div class="usertext">{e(q)}</div>')
            st.markdown(reply)
            sources(docs)
        prompts = SUGGESTIONS if trip.profile else ["Tell me about Vancouver Aquarium.", "What can I do in Miami?", "What are the admission prices for Science World?"]
        question = None
        with st.container(horizontal=True,gap="xsmall"):
            for i,prompt in enumerate(prompts):
                if st.button(prompt,key=f"suggest{i}"):
                    question = prompt
        st.caption("Trip changes stay in this session. Rain and cost suggestions update the plan. Avoid entering personal information.")
        message = st.chat_input("Ask about your next adventure…",max_chars=600)
        question = question or message
        if question:
            with st.spinner("Checking your plan and travel sources…"):
                reply,docs = answer(question,trip)
            S.thread = (S.thread+[(question,reply,docs)])[-16:]
            st.rerun()
