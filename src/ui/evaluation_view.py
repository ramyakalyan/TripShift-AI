"""Read-only dashboard. Never imports the generation adapter or runs a benchmark."""
import json
from src.ui.components import st, section, icon, e, note, ROOT
from src.evaluation import OUT, METHODS, load, read, cases
from src.evaluation_report import targets, status, pct, fmt, insights
from src.reviews import Reviews, tasks
from src.comparison import results, report_html


def table(rows, hide_index=True, height=None):
    if not rows:
        return
    head = "".join(f"<th>{e(k)}</th>" for k in rows[0])
    body = ""
    for row in rows:
        cells = "".join(f'<td data-title="{e(k)}">{e(v)}</td>' for k,v in row.items())
        body += f"<tr>{cells}</tr>"
    st.html(f"""<style>
    .evGrid{{background:white;border:1px solid #e8e9ed;border-radius:18px;overflow:auto}}
    .evGrid table{{width:100%;font-size:14px;border-collapse:collapse;table-layout:auto;color:#102a43}}
    .evGrid th,.evGrid td{{padding:12px 16px;text-align:left;vertical-align:top;border:0;border-bottom:1px solid #edf0f3;overflow-wrap:anywhere}}
    .evGrid th{{position:sticky;top:0;background:#e8f5f3;font-weight:600}}
    .evGrid td:first-child{{font-weight:600}}
    .evGrid td:nth-child(5){{max-width:320px}}
    @media(max-width:760px){{
      .evGrid table,.evGrid tbody,.evGrid tr{{display:block}}
      .evGrid thead{{display:none}}
      .evGrid tr{{padding:12px 16px;border-bottom:1px solid #e8e9ed}}
      .evGrid td{{display:grid;grid-template-columns:35% 1fr;gap:10px;padding:4px 0;border:0}}
      .evGrid td:first-child{{display:block;margin-bottom:5px}}
      .evGrid td:not(:first-child):before{{content:attr(data-title);font-size:13px;color:#60656F}}
    }}</style><div tabindex="0" class="evGrid" style="max-height:{height or 490}px"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>""")


def cards(m):
    html = ""
    for row,key in zip(targets(m),("explore","adapt","KEEP","plan")):
        label,target,value,n,total,_,_,caption = row
        state = status(row)
        if label=="Average response" and m["latency"]["Live"]["average"] is not None:
            value = f'{m["latency"]["Live"]["average"]/1000:.2f} s'
        if state==value=="Pending":
            state = "Awaiting review"
        color = {"Below target":"#92530c","Achieved":"#196a49"}.get(state,"#60656F")
        html += f'<div class="stat"><div class="stathead">{icon(key)}{label}</div><strong>{value}</strong><b style="font-size:13px;color:{color}">{state}</b><div class="small">Target {e(target)} · {n} of {total}<br>{caption}</div></div>'
    st.html(f'<div class="stats">{html}</div>')
    st.caption(f"{m['n']} questions · {m['tests']} retrieval measurements · {m['labels']} human-approved label sets · {m['timestamp'][:10]} UTC")


def bars(m):
    section("Retrieval comparison")
    colors = ["#2463B5","#102A43","#007F7B"]
    legend = "".join(f'<span style="color:{color}">● {name}</span> ' for color,name in zip(colors,METHODS))
    chart = ""
    for key,label in [("precision","Precision@5"),("hit","Hit@5"),("mrr","First relevant rank · MRR@5")]:
        chart += f'<div style="margin:20px 0 10px;font-weight:600">{label}</div>'
        for name,color in zip(METHODS,colors):
            value = m["methods"][name][key]
            if value is None:
                continue
            score = pct(value) if key!="mrr" else f"{value:.3f}"
            chart += f'<div style="display:grid;grid-template-columns:72px 1fr 54px;gap:8px;align-items:center;font-size:13px;margin:5px 0"><span>{name}</span><div style="background:#f1f3f6;border-radius:9px"><div style="width:{100*value}%;background:{color};height:10px;border-radius:9px"></div></div><b style="text-align:right">{score}</b></div>'
    st.html(f'<div class="panel"><div style="font-size:14px;word-spacing:3px">{legend}</div>{chart}</div>')
    st.caption("Precision counts relevant slots out of five. Hit counts questions with any match. MRR gives more credit for earlier matches. One relevant document caps precision at 20%.")
    st.caption(f"Current label ceiling · {pct(m['ceiling'])}. The 90% target is unreachable with these label counts and five fixed slots.")
    st.write(insights(m)[0])
    table([{"Method":k,"Recall@5":pct(v["recall"]),"Recall cases":v["recall_n"],"Mean search":fmt(v["ms"]),
                   "Held-out Hit@5":pct(m["held"][k]["hit"])} for k,v in m["methods"].items()],hide_index=True)
    section("Performance by question category")
    st.caption("Hit@5 by method. Refusal and memory checks use separate criteria.")
    result = read("generation_results.csv")
    categories = []
    for cat,values in m["categories"].items():
        group = [r for r in result if r["category"]==cat]
        checks = [r for r in group if cat in ("Conversation","Unsupported destination","Missing information","Capabilities","Adversarial") or r["id"]=="Q21"]
        categories.append({"Category":cat,"Cases":len(group),**{k:pct(v["hit"]) if v["n"] else "—" for k,v in values.items()},
                      "Local checks":f"{sum(r['status']=='Passed' for r in checks)}/{len(checks)}" if checks else "—"})
    table(categories)


def latency(m):
    section("Response time")
    times = m["latency"]
    chart = ""
    limit = max([11000]+[v["average"] or 0 for v in times.values()])
    for k,v in times.items():
        if not v["n"]:
            continue
        chart += f'<div style="font-size:14px;margin:14px 0 7px">{k} · {fmt(v["average"])}</div><div style="position:relative;background:#edf0f3;height:9px;border-radius:8px"><div style="position:absolute;left:{1000000/limit}%;height:17px;top:-4px;border-left:2px solid #A76211"></div><div style="height:9px;border-radius:8px;background:#007F7B;width:{100*v["average"]/limit}%"></div></div>'
    if chart:
        st.html('<div class="panel"><b>Mean elapsed time</b><div class="small">Amber line · 10 s target for successful live answers only</div>'+chart+'</div>')
    table([{"Path":k,"Cases":v["n"],"Median":fmt(v["median"]),"Average":fmt(v["average"]),"P95":fmt(v["p95"])}
                  for k,v in {**times,"Live generation":m["generation"]}.items() if v["n"] or k=="Live"],hide_index=True)
    st.caption(f"Startup {fmt(m['startup'])} · First search {fmt(m['cold'])}. Failed requests and local responses are excluded from the live target.")


def responsible(m):
    section("Responsible AI")
    table([{"Check":k,"Result":v,"Meaning":desc} for k,v,desc in [
        ("Fallback accuracy",pct(m["fallback"]),f"{m['fallback_n']} requests requiring a refusal · target 100%"),
        ("Citation validity",pct(m["valid"]),f"{m['links']} displayed links checked against retrieved IDs and URLs"),
        ("Citation support",pct(m["support"]),f"{m['support_n']} claim references reviewed for factual support"),
        ("Citation coverage",pct(m["coverage"]),"Share of all claims with supporting references"),
        ("Unsupported or contradicted",str(m["unsupported"]) if m["unsupported"] is not None else "Pending","Only reviewed claims count"),
        ("Manual review",f"{m['reviewed']} of {m['claims']}","Reviewed factual claims"),
        ("Answer relevance",f"{m['relevance']:.2f}/2" if m["relevance"] is not None else "Pending",f"{m['relevance_n']} reviewed answers")]],hide_index=True)
    st.caption(f"References present on {m['cited_claims']}/{m['claims']} claims. AI proposals only · {m['proposed_support']} supported claims and {m['proposed_full']} fully relevant answers. These do not count towards reviewed scores.")
    cost = m["estimated_usd"]
    st.caption(f"{m['calls']} model calls · {m['live']} usable answers · "+("Estimated USD 0.00 at verified free rates" if cost==0 else "Cost unavailable"))
    st.caption("Input / output tokens · "+" / ".join(str(m[k]) if m[k] is not None else "Unavailable" for k in ("tokens_in","tokens_out"))+" · Counts require complete provider reporting.")
    if m["live"]:
        st.caption("Successful sample only · "+", ".join(m["live_configs"])+f" · {m['live_input']} input / {m['live_output']} output tokens · mean USD {m['per_answer']} per answer".replace("None","unavailable"))
    if not m["live"]:
        note("No model answer passed through to review. Faithfulness, source quality and live answer speed are pending.",True)


def explore():
    section("Test case explorer")
    term = st.text_input("Search questions",placeholder="Try aquarium, pricing or Q03").strip().casefold()
    left,right = st.columns(2)
    choice = left.selectbox("Status",["All","Passed","Failed","Pending review","Unsupported questions"])
    method = right.selectbox("Evaluation",["Workflow",*METHODS])
    qmap = {r["id"]:r for r in cases()}
    errors = {r["id"]:r for r in read("failure_analysis.csv")}
    data = read("generation_results.csv") if method=="Workflow" else [r for r in read("retrieval_results.csv") if r["method"]==method]
    filtered = {}
    for r in data:
        q = qmap[r["id"]]
        if term and term not in " ".join(q.values()).casefold():
            continue
        state = r.get("status") or ("Passed" if r["hit"]=="1" else "Failed")
        if choice=="Unsupported questions":
            if not q["fallback"]:
                continue
        elif choice not in ("All",state):
            continue
        filtered[q["id"]] = {"Question":q["id"]+" · "+q["question"],"Category":q["category"],
            "Method":method if method!="Workflow" else ("Memory" if r["kind"]=="Memory" else ("Hybrid · " if r.get("retrieval_ms") not in (None,"0","0.0","") or r.get("sources") else "")+r["kind"]),"Expected behavior":q["behavior"],
            "Actual result":r.get("result") or r.get("retrieved") or "No match","Status":state,
            "Time":fmt(float(r["ms"])) if r["ms"] else "—"}
    if not filtered:
        st.info("No cases match these filters. Use Workflow for unsupported requests.")
        return
    st.caption("Search passes require a hit in five. Workflow passes require the specified behavior. Unreviewed answers remain pending.")
    table(list(filtered.values()),height=360)
    code = st.selectbox("Inspect a case",list(filtered),format_func=lambda i:filtered[i]["Question"])
    q = qmap[code]
    row = next(r for r in data if r["id"]==code)
    with st.expander("Answer and supporting evidence",expanded=True):
        st.write(q["question"])
        st.caption(f"{q['split'].title()} · {q['destination']} · {q['preferences']} · {q['prior_context']}")
        st.markdown("**Expected**")
        st.write(q["facts"]+" "+q["behavior"])
        st.markdown("**Actual**")
        st.write(filtered[code]["Actual result"])
        if row.get("model"):
            st.caption(row["model"]+" · "+(row["api_error"] or "Live"))
        st.caption(q["criteria"]+" · Expected documents "+(q["documents"] or "None"))
        if row.get("kind")=="Live":
            published=Reviews().all(published=True)
            for c in tasks("Claims"):
                if c["id"]==code:
                    st.write(c["claim"])
                    human=published.get(c["key"],{}).get("choice",c["final_status"])
                    st.caption(c["proposed"]+" · Human assessment · "+(human or "Pending"))
        if code in errors and method=="Workflow":
            err = errors[code]
            note(err["cause"]+" "+err["fix"],True)
        if method=="Workflow":
            response = next(v for v in load("snapshot.json")["responses"] if v["id"]==code)
            ids = [h["metadata"]["document_id"] for h in response.get("retrieved_chunks",[])]
            if row.get("sources"):
                ids = [d["document_id"] for d in documents() if d["source_url"] in row["sources"].split()]
        else:
            ids = row["retrieved"].split()
        docs = {v["document_id"]:v for v in documents()}
        if not ids:
            st.caption("No retrieved passages recorded for this step.")
        for key in dict.fromkeys(ids):
            d = docs[key]
            st.markdown(f"[{key} · {d['name']}]({d['source_url']})")
            st.caption(d["description"])
        if q["documents"]:
            st.caption("Phase 8 reference labels · fixed for comparison")
            for key in q["documents"].split():
                st.markdown(f"[{key} · {docs[key]['title']}]({docs[key]['source_url']})")


def documents():
    return json.loads((ROOT/"data/processed/travel_documents.json").read_text("utf-8"))


def downloads():
    section("Download results")
    for i,(label,file) in enumerate([("Evaluation results CSV","generation_results.csv"),("Retrieval comparison CSV","retrieval_results.csv"),
                                     ("Human review worksheet","claim_review.csv"),("Evaluation report HTML","evaluation_report.html")]):
        if i%2==0:
            cols = st.columns(2)
        path = OUT/file
        if path.is_file():
            data = report_html(Reviews().metrics()) if file.endswith("html") else path.read_bytes()
            cols[i%2].download_button(label,data,file,"text/html" if file.endswith("html") else "text/csv",
                                      icon=":material/download:",on_click="ignore")


def reliability():
    d = results()
    section("Live reliability")
    c = d["counts"]
    st.caption("Runtime verification · model calls include failover. A usable request may finish with a labeled source excerpt.")
    from src.ui.components import stats
    stats([("explore","AI responses",f"{c['Validated model responses']} / {c['Model attempts']}","Validated answers per model attempt"),
           ("REVIEW","Failed attempts",c["Failed attempts"],f"{c['Rate limits']} rate limited · {c['Truncations']} truncated"),
           ("plan","Retrieval only",c["Retrieval only"],"Source excerpts without AI"),
           ("KEEP","Usable responses",f"{c['Requests with usable output']} / {c['User requests']}","User requests including excerpts")])
    st.caption(f"Mean time across all requests · {fmt(d['end_user']['average'])}   |   Retrieval-only path · {fmt(d['source_only']['average'])}. Completion does not establish answer quality.")
    section("Before and after")
    st.caption("Same development questions and provisional labels. Live samples differ in size and scope. pp means percentage points.")
    table(d["comparison"],height=620)
    st.write("Both repaired hybrid and semantic-first retrieval found evidence on every positive development question. The repaired hybrid ranked it earlier on average.")
    st.caption("Short sample · live reliability is still uncertain. A truncated answer followed by rate limiting required a slower source-only response.")
    with st.expander("How to read the scores"):
        st.write("Precision@5 counts relevant documents divided by five, even if fewer were returned. Recall@5 counts the share of all known relevant documents found, only for complete label sets.")
        st.write("Hit@5 asks whether any relevant source appeared. MRR@5 rewards finding it earlier, from one for first place down to zero when absent.")
        st.write("Faithfulness is the share of reviewed claims supported by evidence. Citation validity checks the link and identifier against the retrieved source. Human reviewers separately assess whether that source supports the claim.")
        st.write("Fallback accuracy counts expected refusals with the right reason before generation. False refusals measure how often the workflow declines an answerable question.")
    with st.expander("Inspect live verification"):
        for r in load("phase9/runtime.json")["requests"]:
            st.write("**"+r["question"]+"**")
            st.caption(" · ".join(a["model"]+" — "+a["status"] for a in r["attempts"])+" · "+fmt(r["ms"]))
            st.markdown(r["answer"])


def dashboard():
    section("AI Performance")
    st.write("How reliably TripShift finds information and generates grounded recommendations.")
    try:
        m = Reviews().metrics()
        if not m.get("methods"):
            raise ValueError
        reliability()
        section("Phase 8 benchmark and human review")
        st.caption("Full original benchmark · separate from the development and live checks above. Human scores reflect locally published decisions.")
        cards(m)
        bars(m)
        latency(m)
        responsible(m)
        explore()
        section("What we learned")
        for text in insights(m)[1:]:
            st.write("• "+text)
        downloads()
    except (OSError,ValueError,KeyError,TypeError,StopIteration):
        st.info("Evaluation files are unavailable or incomplete. Refresh the offline report to see these results.")
