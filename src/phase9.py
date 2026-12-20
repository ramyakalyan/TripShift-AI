"""Paired, development-only recheck. Phase 8 files are read-only inputs."""
from datetime import datetime, timezone
from time import perf_counter
import json
from src.evaluation import OUT, cases, score, summary, load, read, write, avg, citation_checks, followup
from src.graph import build_graph
from src.retrieval import Retriever
from src import llm

DIR = OUT/"phase9"


def put(name,data):
    DIR.mkdir(exist_ok=True)
    path = DIR/name
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")
    tmp.replace(path)


def development():
    from src.hybrid_search import select
    from src.metadata_filters import interpret,Filters
    engine = Retriever()
    dev = [q for q in cases() if q["split"]=="development"]
    baseline = load("snapshot.json")
    records = [dict(r,method="Before") for r in baseline["rows"]
               if r["split"]=="development" and r["method"]=="Hybrid"]
    checks = []
    def stop(_):
        raise llm.ConfigurationError("Offline boundary")
    graph = build_graph(engine,stop)
    for q in dev:
        if q["prior_context"]:
            checks.append(followup(q,engine))
            continue
        r = graph.invoke({"question":q["question"]})["response"]
        checks.append(dict(id=q["id"],expected=q["fallback"],reason=r["reason"],
            reached_generation=r["reason"]=="configuration",ms=r["total_ms"]))
        if q["fallback"]:
            continue
        result = engine.search(q["question"])
        intent,_ = interpret(q["question"],Filters(),engine.names)
        # Same candidate union and gates, with semantic rank ahead of BM25-only hits.
        trial = [dict(h,rrf=1/(h.get("semantic_rank",11)+1)) for h in result["fused"]]
        for label,hits in [("Repaired hybrid",result["results"]),
                           ("Semantic first",select(trial,intent,engine.activities,5)[0] if intent else [])]:
            ids = list(dict.fromkeys(h["metadata"]["document_id"] for h in hits))[:5]
            records.append(dict(id=q["id"],split=q["split"],category=q["category"],question=q["question"],method=label,
                            expected=q["documents"],retrieved=" ".join(ids),ms=result["timing_ms"]["hybrid"] if label=="Repaired hybrid" else None,
                            **score(ids,q["documents"].split(),q["complete"]=="yes")))
    groups = {k:summary([r for r in records if r["method"]==k]) for k in ("Before","Repaired hybrid","Semantic first")}
    for value in groups.values():
        assert value["n"]==len(records)//3
    negatives = [r for r in checks if r.get("expected")]
    positives = [r for r in checks if r.get("expected")==""] 
    previous = {r["id"]:r for r in baseline["responses"]}
    result = dict(methods=groups,checks=checks,negative_n=len(negatives),positive_n=len(positives),
        fallback_before=avg(previous[r["id"]].get("reason")==r["expected"] for r in negatives),
        fallback_after=avg(r["reason"]==r["expected"] for r in negatives),
        false_before=sum(previous[r["id"]]["kind"]=="Fallback" for r in positives),
        false_after=sum(not r["reached_generation"] for r in positives))
    put("development.json",result)
    write("phase9/rankings.csv",records)
    print(groups)
    print([(r["id"],r.get("reason"),r.get("passed")) for r in checks])


if __name__=="__main__":
    development()
