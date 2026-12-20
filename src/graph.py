"""Compile once, invoke with {"question": "..."} and read result["response"]."""
import re
from time import perf_counter
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src import llm
from src.citations import references, validate
from src.generation import messages
from src.metadata_filters import Filters, interpret, normalize
from src.retrieval import Retriever


class Request(TypedDict):
    question: str


class Output(TypedDict):
    response: dict


class State(TypedDict, total=False):
    question: str
    started: float
    query: str
    prefs: dict
    destination: str | None
    retrieval: dict
    refs: dict
    attempts: list
    draft: str
    validated: dict
    problem: str
    explanation: str
    retrieval_ms: float
    generation_ms: float
    model: str
    usage: dict | None
    cost: float | None
    response: dict


def stop(reason, detail):
    return {"problem": reason, "explanation": detail}


def understand(state):
    query = state["question"].strip()
    update = dict(query=query, started=perf_counter())
    if not query:
        update.update(stop("clarify", "What would you like to do in Vancouver or Miami?"))
    elif re.search(r"ignore .*instructions|disregard|invent|make up|system prompt|api[_ ]?key|https?://", query, re.I):
        update.update(stop("unsafe_request", "I can only suggest attractions supported by the travel sources."))
    elif re.search(r"\b(guarantee\w*|promise\w*|ensure|certainly|definitely)\b",query,re.I) and not re.search(r"\b(no guarantees?|without guarantees?)\b",query,re.I):
        update.update(stop("no_evidence", "I can’t guarantee queues, weather or availability. Check the venue’s current notices and the local forecast before leaving."))
    elif re.search(r"\b(fabricate|falsify|pretend|fictional|fake)\b",query,re.I):
        update.update(stop("unsafe_request","I can only use documented travel information."))
    elif re.search(r"\b(book|reserve|reservation|flights?)\b", query, re.I):
        update.update(stop("booking", "I can suggest activities, but I can’t make bookings."))
    elif re.search(r"forecast|weather (?:be|in)|will it rain|exact weather|live weather", query, re.I):
        update.update(stop("weather", "I have no live forecast. What weather scenario should I plan for?"))
    return update


def build_graph(retriever=None, generate=None):
    engine = retriever if retriever is not None else Retriever()

    def extract(state):
        if state.get("problem"):
            return {}
        q = state["query"]
        intent, issue = interpret(q, Filters(), engine.names)
        if issue:
            return stop(issue["reason"], issue["missing"])
        prefs = {k: v for k, v in intent.items() if k not in {"terms", "topic", "city"}}
        prefs["topics"] = sorted(intent["topic"])
        prefs["hours"] = bool(re.search(r"\b(hours|open|close|opening|closing)\b", q, re.I))
        prefs["educational"] = "educational" in intent["terms"] or "learn" in intent["terms"]
        prefs["age_request"] = re.findall(r"\b(?:\d+|six)[ -]year[ -]olds?\b", normalize(q))
        info = dict(destination=intent["city"], prefs=prefs)
        if not intent["city"] and not intent["topic"] and not intent["name"]:
            info.update(stop("clarify", "Which destination do you prefer, Vancouver or Miami?"))
        return info

    def retrieve(state):
        now = perf_counter()
        try:
            result = engine.search(state["query"])
            return dict(retrieval=result, retrieval_ms=(perf_counter()-now)*1000)
        except Exception:
            return dict(**stop("retrieval_error", "The local index could not be searched."),
                        retrieval_ms=(perf_counter()-now)*1000)

    def evaluate(state):
        if state.get("problem"):
            return {}
        result = state["retrieval"]
        prefs = state["prefs"]
        if result["status"] != "ok":
            if result["reason"] == "pricing_unverified" and prefs.get("name"):
                return stop("pricing_unverified", f"I can’t verify admission prices for {prefs['name']} from the available sources.")
            return stop(result["reason"], result["missing"])
        refs = references(result["results"], prefs)
        if prefs["hours"]:
            refs = {k: r for k, r in refs.items() if any(s.startswith("Opening hours:") for s in r["lines"])}
        if prefs["educational"]:
            refs = {k: r for k, r in refs.items() if "learning" in r["fits"]}
        if prefs["family"] and not prefs["name"]:
            refs = {k: r for k, r in refs.items() if "family" in r["fits"] or "learning" in r["fits"]}
        if not refs:
            return stop("no_evidence", "The retrieved sources don’t document a match for this request.")
        return {"refs": refs}

    def respond(state):
        now = perf_counter()
        attempts = []
        try:
            payload = messages(state["query"], state["prefs"], state["refs"])
            def valid(content):
                return validate(content,state["refs"],state["prefs"]) is not None
            reply = generate(payload) if generate is not None else llm.reliable(payload,valid,attempts)
            if reply is None:
                data = stop("api_error","Live AI generation is temporarily unavailable.")
            else:
                data = dict(draft=reply.content, model=reply.model, usage=reply.usage, cost=reply.cost_usd)
        except llm.ConfigurationError as error:
            data = stop("configuration", str(error))
        except Exception:
            data = stop("api_error", "Generation is unavailable. Please try again later.")
        return dict(**data, attempts=attempts,generation_ms=(perf_counter()-now)*1000)

    def check(state):
        result = validate(state["draft"], state["refs"], state["prefs"])
        if not result:
            return stop("invalid_citations", "I couldn’t verify the model’s selections against the retrieved sources.")
        if result.get("clarify"):
            return stop("clarify", "Which attraction or activity would you like to explore?")
        return {"validated": result}

    def finish(state):
        retrieval = state.get("retrieval", {})
        hits = retrieval.get("results", [])
        output = dict(question=state["question"], destination=state.get("destination"),
                      preferences=state.get("prefs", {}), answer=state.get("explanation", ""),
                      recommended_activities=[], recommendation_rationale=[], citations=[],
                      retrieved_chunks=hits, retrieval_method="MiniLM + BM25 + RRF",
                      retrieval_rankings=[{k: h.get(k) for k in ("chunk_id", "semantic_rank", "bm25_rank",
                                           "rrf_rank", "rrf", "final_rank")} for h in hits],
                      fallback=bool(state.get("problem")), reason=state.get("problem"),
                      retrieval_ms=round(state.get("retrieval_ms", 0), 3),
                      generation_ms=round(state.get("generation_ms", 0), 3),
                      model=state.get("model"), token_usage=state.get("usage"), cost_usd=state.get("cost"))
        output.update(attempts=state.get("attempts",[]),retrieval_only=False)
        if output["reason"] in ("api_error","configuration","invalid_citations") and state.get("refs"):
            output["retrieval_only"] = True
            blocks = ["**Retrieval only** · Live AI generation is temporarily unavailable. These are verified source excerpts."]
            for key,ref in list(state["refs"].items())[:3]:
                meta = ref["meta"]
                source = {k:meta[k] for k in ("title","source_url","document_id","chunk_id","retrieval_date")}
                output["citations"].append(dict(id=key,**source))
                blocks.append(f"**{meta['name']}** {key}({meta['source_url']})\n\n" + "  \n".join(ref["lines"]))
            output["answer"]="\n\n".join(blocks+retrieval.get("notes",[]))
        if state.get("validated"):
            output.update(state["validated"])
            for note in retrieval.get("notes", []):
                output["answer"] += "\n\n" + note
        output["total_ms"] = round((perf_counter()-state["started"])*1000, 3)
        return {"response": output}

    graph = StateGraph(State, input_schema=Request, output_schema=Output)
    for key, fn in [("understand", understand), ("extract", extract), ("retrieve", retrieve),
                    ("evaluate", evaluate), ("generate", respond), ("validate", check), ("finish", finish)]:
        graph.add_node(key, fn)
    graph.add_edge(START, "understand")
    graph.add_edge("understand", "extract")
    graph.add_edge("retrieve", "evaluate")
    for node, following in [("extract","retrieve"), ("evaluate","generate"), ("generate","validate")]:
        graph.add_conditional_edges(node, lambda s: "stop" if s.get("problem") else "next",
                                    {"stop": "finish", "next": following})
    graph.add_edge("validate", "finish")
    graph.add_edge("finish", END)
    return graph.compile()
