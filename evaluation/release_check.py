"""Read saved human decisions and replay the locked split. No provider calls."""
from collections import Counter
from datetime import datetime, timezone
from src.baseline import verify
import json
import sqlite3
from src.evaluation import ROOT, OUT, METHODS, read, load, cases, benchmark, summary, citation_checks, write
from src.reviews import OPTIONS, tasks, PRIVATE
from src.evaluation_report import quality


def review_counts():
    with sqlite3.connect((PRIVATE/"reviews.db").as_uri()+"?mode=ro",uri=True) as db:
        db.row_factory=sqlite3.Row
        events=list(db.execute("select seq,task,choice,support from decisions order by seq"))
        published=db.execute("select max(seq) from publications").fetchone()[0] or 0
        print("Database integrity",db.execute("pragma quick_check").fetchone()[0],"events",len(events),"published through",published)
    for scope,limit in [("published",published),("saved",float("inf"))]:
        decisions={r["task"]:r for r in events if r["seq"]<=limit}
        groups={g:tasks(g) for g in OPTIONS}
        for group,rows in groups.items():
            print(scope,group,Counter(decisions[r["key"]]["choice"] if r["key"] in decisions else "missing" for r in rows))
            if scope=="saved":
                print("unpublished",[(i+1,r["id"]) for i,r in enumerate(rows) if r["key"] in decisions and decisions[r["key"]]["seq"]>published])
        print("unmapped",len(decisions.keys()-{r["key"] for rows in groups.values() for r in rows}))
        for row in groups["Claims"]:
            if row["key"] in decisions:
                entry=decisions[row["key"]]
                row.update(final_status=entry["choice"],citation_support=entry["support"])
        for row in groups["Answer relevance"]:
            if row["key"] in decisions:
                row["relevance_0_to_2"]=decisions[row["key"]]["choice"]
        print(quality(groups["Claims"],groups["Answer relevance"]))
    for name,field in [("claim_review.csv","final_status"),("label_review.csv","status"),("answer_review.csv","relevance_0_to_2")]:
        print(name,"filled",sum(bool(row[field]) for row in read(name)))


def run():
    review_counts()
    print("Frozen records verified", verify(ROOT))
    from src.retrieval import Retriever
    from src.graph import build_graph
    from src.llm import ConfigurationError
    import numpy as np
    engine=Retriever()
    vectors=np.array(engine.collection.get(include=["embeddings"])["embeddings"])
    assert np.isfinite(vectors).all() and np.allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-5)
    print("vectors",engine.collection.name,vectors.shape,"max tokens",max(engine.model.count(c["text"]) for c in engine.chunks.values()),engine.model.limit)
    required=[q for q in cases() if q["split"]=="held-out"]
    rows=benchmark(engine,required)
    calls=[]
    def offline(_):
        calls.append(True)
        raise ConfigurationError("Offline evaluation boundary")
    graph=build_graph(engine,offline)
    gates=[]
    for q in required:
        before=len(calls)
        r=graph.invoke({"question":q["question"]})["response"]
        gates.append(dict(id=q["id"],expected=q["fallback"] or "generation boundary",
                          observed="generation boundary" if len(calls)>before else r["reason"],
                          source_only_links=citation_checks(r)))
    data=dict(timestamp=datetime.now(timezone.utc).isoformat(),questions=len(required),
              methods={m:summary([row for row in rows if row["method"]==m]) for m in METHODS},gates=gates)
    print(json.dumps(data))
    for name,group in [("Phase 8",[load(r["id"]+".live.json") for r in read("generation_results.csv") if r["kind"]=="Live"]),
                       ("Phase 9",load("phase9/runtime.json")["requests"])]:
        for fallback in (False,True):
            checks=[x for r in group if r["fallback"]==fallback for x in citation_checks(r)]
            if checks:
                print(name,"fallback",fallback,"links",sum(checks),len(checks))
    write("release_heldout.csv",rows)
    (OUT/"release_heldout.json").write_text(json.dumps(data,indent=2),encoding="utf8")


if __name__=="__main__":
    run()
