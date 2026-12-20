import csv
import json
from statistics import median
from src.ui.components import S, st, ROOT, heading, section, icon, e, note, stats, catalog, engine


def knowledge():
    rows,docs = catalog()
    chunks = json.loads((ROOT/"data/processed/chunks.json").read_text("utf-8"))
    with st.spinner("Checking the local index…"):
        db = engine()
    from src.embeddings import MODEL
    stats([("plan","Verified sources",len(docs),"Reviewed pages"),("adapt","Chunks",len(chunks),"Searchable passages"),
           ("explore","Indexed vectors",db.collection.count(),"Local Chroma collection"),
           ("pin","Destinations",len({r["destination"] for r in rows.values()}),f"{len(rows)} attractions")])
    section("Travel library")
    st.caption(f"Embedding model · {MODEL}   |   Last source review · {max(d['retrieval_date'] for d in docs)}")
    for city in sorted({d["destination"] for d in docs}):
        group = [d for d in docs if d["destination"]==city]
        with st.expander(f"{city} · {len(group)} sources"):
            for d in group:
                st.markdown(f"{d['document_id']} · [{d['name']} — {d['title']}]({d['source_url']})")


def explorer():
    saved = S.get("explore")
    with st.form("queryform"):
        q = st.text_input("Test a travel question",value=saved["query"] if saved else "Where can children see marine animals?")
        run = st.form_submit_button("Explore retrieval",type="primary")
    if S.get("last_graph") and st.button("Inspect latest AI question"):
        S.explore = S.last_graph
        saved = S.explore
    if run and q.strip():
        with st.spinner("Searching the local travel library…"):
            saved = S.explore = dict(query=q,retrieval=engine().search(q),response=None)
    if not saved:
        st.caption("Run a local search or ask a question in Ask TripShift. Exploring retrieval uses no model credits.")
        return
    r,answer = saved["retrieval"],saved["response"]
    st.html(f'<div class="panel"><div class="eyebrow">Question</div><b>{e(saved["query"])}</b></div>')
    stages = [True,bool(r and r["semantic"]),bool(r and r["fused"]),bool(r and r["results"]),
              bool(answer and answer["model"]), bool(answer and answer["citations"])]
    st.html('<div class="workflow">'+''.join(f'<div class="{"done" if done else ""}">{icon("KEEP",14) if done else ""} {s}</div>' for s,done in zip(
            ["Question","Retrieve","Combine","Validate","Generate","Cite"],stages))+"</div>")
    st.caption("Checks indicate completed stages. Validation checks for supporting passages. A local search stops before generation.")
    if not r:
        note(answer["answer"])
        return
    from src.metadata_filters import Filters,interpret
    intent,_ = interpret(saved["query"],Filters(),engine().names)
    st.caption(f"Destination · {(intent or {}).get('city') or ('Unsupported' if r['reason']=='unsupported_destination' else 'All')}   |   Retrieval · {r['timing_ms']['hybrid']:.1f} ms")
    if answer:
        st.caption(f"Workflow · {answer['total_ms']:.1f} ms   |   Generation stage · {answer['generation_ms']:.1f} ms")
        if answer["model"]:
            st.write("Model · "+answer["model"])
        if answer["token_usage"]:
            st.write("Reported tokens",answer["token_usage"])
        if answer["cost_usd"] is not None:
            st.write(f"Reported cost · USD {answer['cost_usd']:.6f}")
    if r["missing"]:
        note(r["missing"],True)
    st.caption("The numbers are ranking scores, not confidence percentages. Reciprocal rank fusion combines positions from the two searches.")
    for col,key,label,score in zip(st.columns(3),["bm25","semantic","fused"],["Keyword · BM25","Semantic · MiniLM","Combined · RRF"],["bm25_score","semantic_score","rrf"]):
        with col:
            st.subheader(label,anchor=False)
            for i,hit in enumerate(r[key],1):
                m = hit["metadata"]
                with st.expander(f"{i}. {m['name']}"):
                    st.caption(f"{hit['chunk_id']} · {hit[score]:.5f}")
                    st.write(hit["text"].split("\n",2)[-1])
                    st.markdown(f"[Official source]({m['source_url']})")
            if not r[key]:
                st.caption("No candidates")
    section("Final selected evidence")
    for hit in r["results"]:
        m = hit["metadata"]
        with st.expander(f"{hit['final_rank']}. {m['name']} · {m['document_id']}"):
            st.write(hit["text"].split("\n",2)[-1])
            st.markdown(f"[{m['title']}]({m['source_url']})")
    if not r["results"]:
        st.caption("No passage met the evidence requirements.")


def performance():
    from src.ui.evaluation_view import dashboard
    dashboard()
    path = ROOT/"evaluation/retrieval_comparison.csv"
    if path.is_file():
        with path.open(encoding="utf-8-sig") as f:
            runs = {r["question_id"]:r for r in csv.DictReader(f)}
        times = [float(r["hybrid_ms"]) for r in runs.values() if r["semantic_ms"]]
        if times:
            section("Previous retrieval check")
            st.caption("Single Phase 4 run · Retrieval only. Timing excludes startup and answer generation.")
            stats([("plan","Questions",len(runs),"Demo set"),("explore","Searches",len(times),"Reached retrieval"),
                   ("adapt","Median",f"{median(times):.1f} ms","Search time"),("REVIEW","Fallbacks",sum(r["status"]!="ok" for r in runs.values()),"Insufficient evidence")])
            with st.expander("Review the measured questions"):
                for r in runs.values():
                    st.write(f"{r['question']} · {r['hybrid_ms']} ms · {r['status'].replace('_',' ')}")


def behind():
    heading("Behind the answer","See how TripShift finds and uses travel information.")
    from src.ui.review_view import review
    tabs = {"Knowledge Base":knowledge,"Retrieval Explorer":explorer,"AI Performance":performance,"Review AI Answers":review}
    choice = st.segmented_control("Inspect",list(tabs),default="Knowledge Base",label_visibility="collapsed")
    tabs.get(choice,knowledge)()
