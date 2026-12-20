"""Offline by default. Run development first, then final, then optional free live sample."""
import csv
import json
import math
import re
import hashlib
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evaluation"
METHODS = ("Keyword", "Semantic", "Hybrid")
LIVE = ("Q03", "Q02", "Q05", "Q12", "Q08")


def read(name):
    with (OUT/name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows, fields=None):
    with (OUT/name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def cases():
    truth = {r["id"]: r for r in read("ground_truth.csv")}
    if (OUT/"label_review.csv").exists():
        for r in read("label_review.csv"):
            if r["status"]=="Approved" and r["documents"]==truth[r["id"]]["documents"]:
                truth[r["id"]]["label_review"]="Approved"
    return [dict(q, **truth[q["id"]]) for q in read("test_questions.csv")]


def avg(values):
    v = [x for x in values if x is not None]
    return mean(v) if v else None


def timing(values):
    v = sorted(x for x in values if x is not None)
    return dict(n=len(v), average=avg(v), median=median(v) if v else None,
                p95=v[math.ceil(.95*len(v))-1] if v else None)


def score(ids, expected, complete=False):
    docs = list(dict.fromkeys(ids))[:5]
    expected = set(expected)
    if not expected:
        return {}
    ranks = [n for n, d in enumerate(docs, 1) if d in expected]
    return dict(precision=len(ranks)/5, recall=len(ranks)/len(expected) if complete else None,
                hit=int(bool(ranks)), mrr=1/ranks[0] if ranks else 0)


def summary(rows):
    return dict(n=len(rows), recall_n=sum(r["recall"] is not None for r in rows),
                **{key: avg(r[key] for r in rows) for key in ("precision","recall","hit","mrr","ms")})


def benchmark(engine, questions, experiment=False):
    from src.hybrid_search import fuse, select
    from src.metadata_filters import Filters, interpret
    rows = []
    for q in questions:
        if q["fallback"] or q["prior_context"]:
            continue
        query = q["question"]
        result = engine.search(query)
        intent, _ = interpret(query, Filters(), engine.names)
        t = result["timing_ms"]
        variants = [("Keyword", result["bm25"], t["bm25"]), ("Semantic", result["semantic"], t["semantic"]),
                    ("Hybrid", result["results"], t["hybrid"])]
        if experiment:
            trial = select(fuse(result["semantic"],result["bm25"],10), intent, engine.activities, 5)[0] if intent else []
            variants.append(("RRF 10", trial, None))
        for method, hits, ms in variants:
            ids = list(dict.fromkeys(h["metadata"]["document_id"] for h in hits))[:5]
            metrics = score(ids, q["documents"].split(), q["complete"]=="yes")
            rows.append(dict(id=q["id"], split=q["split"], category=q["category"], question=query,
                             method=method, expected=q["documents"], retrieved=" ".join(ids),
                             ms=ms, **metrics))
    return rows


def citation_checks(response):
    refs = {f"[{i}]": h["metadata"] for i,h in enumerate(response["retrieved_chunks"],1)}
    links = re.findall(r"(\[[^\]]+\])\(([^)]*)\)",response["answer"])
    checks = []
    for key,url in links:
        m = refs.get(key)
        checks.append(bool(m and m["source_url"]==url and any(
            c["id"]==key and all(c[k]==m[k] for k in ("document_id","chunk_id","source_url"))
            for c in response["citations"])))
    return checks


def followup(q, engine):
    from src.memory import TripSession
    from src.sample_trips import sample
    from src.itinerary import paste
    profile = sample("Vancouver")[1]
    compare = q["id"]=="Q18"
    plan = "1 morning Vancouver Art Gallery\n1 afternoon Museum of Vancouver" if compare else "1 morning Stanley Park"
    trip = TripSession()
    trip.new_trip(profile.model_copy(update={"original":paste(plan)}))
    trip.plan(engine)
    start = perf_counter()
    reply = trip.ask(q["question"],engine)
    elapsed = (perf_counter()-start)*1000
    passed = ("Museum of Vancouver" in reply and "48" in reply and "70" in reply and "cheaper" in reply.lower()
              if compare else "Simulated heavy rain" in reply and trip.report["metrics"]["impacted"]==1)
    return dict(id=q["id"], kind="Memory", answer=reply, ms=elapsed, passed=passed)


def run_graph(graph, q, calls):
    before = len(calls)
    start = perf_counter()
    r = graph.invoke({"question":q["question"]})["response"]
    ms = (perf_counter()-start)*1000
    call = calls[-1] if len(calls)>before else None
    if r["reason"]=="configuration" and not call:
        return dict(id=q["id"],kind="Pending", retrieved_chunks=r["retrieved_chunks"])
    if call:
        kind = "API error" if call.get("error") else ("Rejected" if r["fallback"] else "Live")
    else:
        kind = "Fallback"
    passed = (kind=="Fallback" and r["reason"]==q["fallback"]) if q["fallback"] else (
        False if kind in ("Fallback","Rejected") else None)
    return dict(r,id=q["id"],kind=kind,ms=ms,call=call,passed=passed,checks=citation_checks(r))


def local(phase):
    start = perf_counter()
    from src.retrieval import Retriever
    from src.graph import build_graph
    from src.llm import ConfigurationError
    engine = Retriever()
    startup = (perf_counter()-start)*1000
    cold = engine.search("Tell me about Stanley Park.")["timing_ms"]["hybrid"]
    questions = cases()
    if phase=="dev":
        rows = benchmark(engine,[q for q in questions if q["split"]=="development"],True)
        baseline = [r for r in rows if r["method"]!="RRF 10"]
        if not (OUT/"baseline.csv").exists():
            write("baseline.csv",baseline)
        for method in ("Hybrid","RRF 10"):
            print(method,summary([r for r in rows if r["method"]==method]))
        write("before_after_comparison.csv",[r for r in rows if r["method"] in ("Hybrid","RRF 10")])
        return
    rows = benchmark(engine,questions)
    def offline(_):
        raise ConfigurationError("Evaluation stopped before generation.")
    graph = build_graph(engine,offline)
    responses = [followup(q,engine) if q["prior_context"] else run_graph(graph,q,[]) for q in questions]
    save("snapshot.json",dict(startup_ms=startup,cold_ms=cold,rows=rows,responses=responses,
                             timestamp=datetime.now(timezone.utc).isoformat(),fingerprint=fingerprint()))
    write("retrieval_results.csv",rows)


def fingerprint():
    h = hashlib.sha256()
    for p in [OUT/"test_questions.csv",OUT/"ground_truth.csv",ROOT/"data/processed/chunks.json",
              ROOT/"data/processed/activities.csv", *sorted((ROOT/"src").glob("*.py"))]:
        if p.name not in ("evaluation.py","evaluation_report.py"):
            h.update(p.read_bytes())
    return h.hexdigest()


def save(name, data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")


def load(name):
    return json.loads((OUT/name).read_text("utf-8"))


def live(alternate=False):
    import requests
    from decimal import Decimal
    from src import llm
    from src.graph import build_graph
    from src.retrieval import Retriever
    snap = load("snapshot.json")
    if snap["fingerprint"]!=fingerprint():
        raise SystemExit("Local results are stale. Run final first.")
    model = llm.configuration()[0]
    sample = LIVE
    if alternate:
        model, sample = {
            "alternate": ("liquid/lfm-3-1.7b:free", ("Q05","Q12","Q01")),
            "glm": ("z-ai/glm-5.3:free", ("Q24",)),
            "nvidia": ("nvidia/nemotron-3.5-super-vl:free", ("Q23",)),
            "extended": ("nvidia/nemotron-3.5-super-vl:free", ("Q25","Q26")),
        }[alternate]
    catalog = "https://openrouter.ai/api/v1/models"
    price = next((m["pricing"] for m in requests.get(catalog,timeout=12).json()["data"] if m["id"]==model),None)
    if not price or not {"prompt","completion"} <= price.keys() or any(Decimal(x)!=0 for x in price.values()):
        raise SystemExit("Live evaluation pending. Zero pricing could not be confirmed.")
    print("Verified zero price. Maximum estimated USD 0.00.",flush=True)
    engine = Retriever()
    calls = []
    def generate(messages):
        if len(calls)>=len(sample) or (not alternate and llm.configuration()[0]!=model):
            raise llm.ConfigurationError("Stopped")
        record = {"model":model,"output_limit":3000 if alternate=="extended" else 600}
        calls.append(record)
        try:
            return llm.complete(messages, free_model=model, output_limit=record["output_limit"])
        except Exception as error:
            record["error"] = getattr(error,"status_code",None) or type(error).__name__
            raise
    graph = build_graph(engine,generate)
    for q in cases():
        if q["id"] not in sample or len(list(OUT.glob("*.live.json")))>=9:
            continue
        name = q["id"]+".live.json"
        try:
            with (OUT/name).open("x") as f:
                json.dump(dict(kind="Pending",id=q["id"],fingerprint=fingerprint()),f)
        except FileExistsError:
            continue
        response = run_graph(graph,q,calls)
        response.update(fingerprint=fingerprint(),catalog=catalog,price=price,
                        timestamp=datetime.now(timezone.utc).isoformat())
        save(name,response)
        print(q["id"],response["kind"],response["call"],flush=True)
        if (response.get("call") or {}).get("error") in (401,403,402) or response.get("cost_usd"):
            break
        if len(calls)>=2 and all(c.get("error")==429 for c in calls[-2:]):
            break


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("phase",choices=["dev","final","live","alternate","glm","nvidia","extended","report"])
    phase = parser.parse_args().phase
    if phase in ("live","alternate","glm","nvidia","extended"):
        live(False if phase=="live" else phase)
    elif phase!="report":
        local(phase)
    if phase!="dev":
        from src.evaluation_report import build
        build()
