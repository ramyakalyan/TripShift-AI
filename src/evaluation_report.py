"""Rebuild exports from local measurements and bounded, cached OpenRouter requests."""
from html import escape
import re
import hashlib
from src.evaluation import OUT, METHODS, avg, cases, load, read, save, summary, timing, write, fingerprint

def pct(x):
    return "Pending" if x is None else f"{x:.1%}"


def fmt(x):
    return "Pending" if x is None else f"{x:.2f} ms"


def preserve(file, rows, keys, fields):
    old = read(file) if (OUT/file).exists() else []
    previous = {tuple(r[k] for k in keys):r for r in old}
    for r in rows:
        saved = previous.get(tuple(r[k] for k in keys),{})
        for k in fields:
            r[k] = saved.get(k,"")
    return rows


def review(responses, questions):
    claims, answers = [], []
    for r in responses:
        if r["kind"]!="Live":
            continue
        q = questions[r["id"]]
        base = dict(id=q["id"],question=q["question"],answer=r["answer"])
        answers.append(dict(base,expected=q["behavior"],facts=q["facts"],proposal="Pending"))
        annotations = {"Q25":"bc5834fcae42cf29f9c09169007c185172c3f418b0f9a7588ad3f7230298d0e3",
                       "Q26":"ce86f4c9960d0a3df0b0449501a4d29de553539477f12029131b4843fb2a2823"}
        digest = hashlib.sha256((OUT/(q["id"]+".live.json")).read_bytes()).hexdigest()
        if annotations.get(q["id"])==digest:
            answers[-1]["proposal"] = "AI estimate 2/2 · Names the requested place and ties it directly to the requested feature."
            for item in read("claim_annotations.csv"):
                if item["id"]==q["id"]:
                    hit = next(h for h in r["retrieved_chunks"] if h["metadata"]["document_id"]==item["document"])
                    claims.append(dict(base,claim=item["claim"],reference=r["citations"][0]["id"],
                        excerpt=hit["text"],source_url=hit["metadata"]["source_url"],
                        proposed="AI proposal · "+item["proposed"]+" · "+item["reason"]))
            continue
        for a in r["recommended_activities"]:
            ref = a["citation"]
            h = r["retrieved_chunks"][int(ref[1:-1])-1]
            for fact in a["facts"]:
                for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])",fact):
                    claims.append(dict(base,claim=a["name"]+" — "+sentence,reference=ref,
                        excerpt=h["text"],source_url=h["metadata"]["source_url"],
                        proposed="Requires manual review"))
    preserve("claim_review.csv",claims,("id","answer","claim","reference"),("final_status","citation_support","notes"))
    preserve("answer_review.csv",answers,("id","answer"),("relevance_0_to_2","notes"))
    write("claim_review.csv",claims,"id question answer claim reference excerpt source_url proposed final_status citation_support notes".split())
    write("answer_review.csv",answers,"id question answer expected facts proposal relevance_0_to_2 notes".split())
    return claims,answers


def quality(claims,answers):
    reviewed = [c for c in claims if c["final_status"] in ("Supported","Unsupported","Contradicted")]
    supports = [c["citation_support"]=="Yes" for c in claims if c["citation_support"] in ("Yes","No")]
    relevance = [int(r["relevance_0_to_2"]) for r in answers if r["relevance_0_to_2"] in ("0","1","2")]
    return dict(claims=len(claims),reviewed=len(reviewed),faithfulness=avg(c["final_status"]=="Supported" for c in reviewed),
                unsupported=sum(c["final_status"]!="Supported" for c in reviewed) if reviewed else None,
                support=avg(supports),support_n=len(supports),
                coverage=avg(supports) if len(supports)==len(claims) else None,
                relevance=avg(relevance),relevance_n=len(relevance))


def total(rows,key):
    v = [r.get(key) for r in rows]
    return sum(v) if v and None not in v else None


def metrics(snap,questions,responses,claims,answers):
    rows = snap["rows"]
    live = [r for r in responses if r["kind"]=="Live"]
    attempts = [r for r in responses if r.get("call")]
    tokens = [r.get("token_usage") or {} for r in attempts]
    valid = [x for r in live for x in r["checks"]]
    expected = [r for r in responses if questions[r["id"]]["fallback"]]
    development = read("before_after_comparison.csv")
    experiment = {k:{key:avg(float(r[key]) for r in development if r["method"]==k and r[key])
                     for key in ("precision","hit","mrr","recall")} for k in ("Hybrid","RRF 10")}
    return dict(timestamp=snap["timestamp"], startup=snap["startup_ms"],cold=snap["cold_ms"],
        n=len(questions),tests=len(rows),experiment=experiment,
        methods={m:summary([r for r in rows if r["method"]==m]) for m in METHODS},
        held={m:summary([r for r in rows if r["method"]==m and r["split"]=="held-out"]) for m in METHODS},
        categories={c:{m:summary([r for r in rows if r["method"]==m and r["category"]==c]) for m in METHODS}
                    for c in sorted({q["category"] for q in questions.values()})},
        latency={k:timing(r.get("ms") for r in responses if r["kind"]==k) for k in ("Live","API error","Fallback","Memory","Rejected")},
        generation=timing(r.get("generation_ms") for r in live),
        live=len(live),calls=len(attempts),valid=avg(valid),links=len(valid),
        tokens_in=total(tokens,"input_tokens"),tokens_out=total(tokens,"output_tokens"),
        live_input=total([r.get("token_usage") or {} for r in live],"input_tokens"),
        live_output=total([r.get("token_usage") or {} for r in live],"output_tokens"),
        live_configs=sorted(set(r["call"]["model"]+" · "+str(r["call"].get("output_limit",600))+" token limit" for r in live)),
        ceiling=avg(min(5,len(r["expected"].split()))/5 for r in rows),
        reported_usd=total(attempts,"cost_usd"),estimated_usd=0 if attempts and all(r.get("price") and not r.get("cost_usd") for r in attempts) else None,
        per_answer=avg(r["cost_usd"] for r in live) if live and total(live,"cost_usd") is not None else None,
        fallback_n=len(expected),fallback=avg(r.get("passed") is True for r in expected),
        false_refusals=sum(r["kind"]=="Fallback" and not questions[r["id"]]["fallback"] for r in responses),
        labels=sum(q["label_review"]=="Approved" for q in questions.values()),
        proposed_full=sum(a["proposal"].startswith("AI estimate 2/2") for a in answers),
        proposed_support=sum(c["proposed"].startswith("AI proposal · Supported") for c in claims),
        cited_claims=sum(bool(c["reference"] and c["reference"]+"("+c["source_url"]+")" in c["answer"]) for c in claims),
        **quality(claims,answers))


def problem(q,r,hit):
    if r["kind"]=="API error":
        return ("Provider error "+str(r["call"]["error"]), "Provider limit or service error", "Check model availability and retry only by explicit request.")
    if q["fallback"] and not r.get("passed"):
        return ("Expected refusal did not run before generation", "No specific guard for this request", "Add an explicit capability check before retrieval.")
    if r["kind"]=="Rejected":
        return ("Model selection not accepted", "Response format or unsupported evidence selection", "Check constrained JSON compatibility.")
    if r.get("passed") is False or hit==0:
        cause,fix = {
            "Q06":("Outdoor exclusion was read as a required outdoor setting alongside indoor.", "Parse alternate and excluded settings separately."),
            "Q07":("The evidence selector treats extra age wording as required text.", "Separate age intent from term matching and check age bands."),
            "Q08":("The learning gate drops aquarium descriptions without an approved learning category.", "Recognize documented marine exhibits as learning evidence."),
            "Q10":("Extra words about visitors can remove the free garden during evidence selection.", "Normalize price scope before lexical filtering."),
            "Q18":("Cheaper triggers replanning instead of comparing existing stops.", "Distinguish comparison from replacement and use party totals.")
        }.get(q["id"],("Evidence or routing did not satisfy the test.","Inspect candidate ranking and validation."))
        return (r.get("answer") or "No relevant source in the first five",cause,fix)
    return None

def targets(m):
    h = m["methods"]["Hybrid"]
    t = m["latency"]["Live"]
    return [
        ("Faithfulness","≥95%",pct(m["faithfulness"]),m["reviewed"],m["claims"],m["faithfulness"],.95,"Claims verified by a reviewer"),
        ("Retrieval relevance","≥90%",pct(h["precision"]),h["n"],h["n"],h["precision"],.9,"Hybrid Precision@5 · proposed labels"),
        ("Citation validity","100%",pct(m["valid"]),m["links"],m["links"],m["valid"],1,"Links matching retrieved sources"),
        ("Average response","<10 s",fmt(t["average"]),t["n"],m["calls"],t["average"],10000,"Successful live answers only"),
        ("Fallback accuracy","100%",pct(m["fallback"]),m["fallback_n"],m["fallback_n"],m["fallback"],1,"Correct pre-generation refusals")]


def status(row):
    name,_,_,n,total,x,limit,_ = row
    if x is None or (name=="Faithfulness" and n<total):
        return "Pending"
    return "Achieved" if (x<limit if name=="Average response" else x>=limit) else "Below target"


def insights(m):
    methods = m["methods"]
    if not methods["Hybrid"]["n"]:
        return ["No retrieval observations available."]
    top = max(x["precision"] for x in methods.values())
    leaders = [k for k,v in methods.items() if v["precision"]==top]
    categories = {k:v["Hybrid"]["hit"] for k,v in m["categories"].items() if v["Hybrid"]["n"]}
    best = ", ".join(k for k,v in categories.items() if v==max(categories.values()))
    a,b = m["experiment"].values()
    return [
        f"{' and '.join(leaders)} recorded the highest sample Precision@5 ({pct(top)}). Small samples and provisional labels limit comparisons.",
        f"Best hybrid Hit@5 · {best} ({pct(max(categories.values()))}).",
        f"Development only · RRF 60 → 10 moved Precision@5 from {pct(a['precision'])} to {pct(b['precision'])} and Hit@5 from {pct(a['hit'])} to {pct(b['hit'])}. Retained 60 because no additional question found evidence.",
        f"{m['false_refusals']} answerable questions stopped before generation. Check the setting and evidence filters before adjusting fusion.",
        f"{m['live']} usable answers from {m['calls']} live attempts. Review coverage limits conclusions about factual quality."]


def reports(m,results,failures):
    lines = ["# TripShift AI · Evaluation",m["timestamp"],f"{m['n']} questions · {m['tests']} retrieval tests · {m['labels']} human-approved label sets",
             "## Project targets"]
    for row in targets(m):
        name,target,actual,n,total,*_ = row
        lines.append(f"{name} · {actual} / target {target} · {status(row)} · {n} of {total} · {row[-1]}")
    lines += ["## Retrieval comparison",f"Maximum possible Precision@5 under these labels · {pct(m['ceiling'])}"]
    for label in ("methods","held"):
        for k,v in m[label].items():
            lines.append(f"{'Overall' if label=='methods' else 'Held out'} · {k} · n={v['n']} · Precision@5 {pct(v['precision'])} · Recall@5 {pct(v['recall'])} (n={v['recall_n']}) · Hit@5 {pct(v['hit'])} · MRR@5 {v['mrr']:.3f} · {fmt(v['ms'])}")
    lines += ["## What we learned",*insights(m),"## Response time",
              f"Initialization {fmt(m['startup'])} · first retrieval {fmt(m['cold'])}"]
    for k,v in {**m["latency"],"Live generation":m["generation"]}.items():
        lines.append(f"{k} · n={v['n']} · mean {fmt(v['average'])} · median {fmt(v['median'])} · P95 {fmt(v['p95'])}")
    lines += ["## Review and usage",*m["live_configs"],
              f"References present on {m['cited_claims']}/{m['claims']} claims. AI proposals only · {m['proposed_support']} supported claims and {m['proposed_full']} fully relevant answers. Awaiting human review.",
              f"Successful calls only · {m['live_input']} input and {m['live_output']} output tokens · mean reported USD {m['per_answer']} per answer".replace("None","unavailable"),
              f"Claim review {m['reviewed']}/{m['claims']} · citation support {pct(m['support'])} · coverage {pct(m['coverage'])} · unsupported or contradicted {m['unsupported'] if m['unsupported'] is not None else 'Pending'}",
              f"Estimated USD {m['estimated_usd'] if m['estimated_usd'] is not None else 'unavailable'} · input tokens {m['tokens_in'] if m['tokens_in'] is not None else 'unavailable'} · output tokens {m['tokens_out'] if m['tokens_out'] is not None else 'unavailable'}",
              "Precision uses five slots even for a single relevant document. Recall uses only complete labels. Memory tasks and expected refusals are evaluated separately. No failed request counts as an answer.",
              "## Issues"]
    lines += [f"{r['id']} · {r['question']} — {r['actual']} · {r['cause']} · {r['fix']}" for r in failures]
    lines += ["## Cases"]+[f"{r['id']} · {r['question']} · {r['status']} · {r['result']}" for r in results]
    (OUT/"evaluation_report.md").write_text("\n\n".join(lines),encoding="utf-8")
    html = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>TripShift AI · Evaluation</title><style>body{background:#f5f5f7;color:#102a43;font:16px/1.6 system-ui;max-width:960px;margin:auto;padding:4vw}
    h1{letter-spacing:-.04em;font-size:clamp(30px,5vw,52px)}h2{color:#007571;margin-top:36px}p{background:white;border:1px solid #e8e9ed;border-radius:18px;padding:16px 22px;overflow-wrap:anywhere;break-inside:avoid}</style><main>"""
    for line in lines:
        tag = "h2" if line.startswith("##") else "h1" if line.startswith("#") else "p"
        html += f"<{tag}>{escape(line.lstrip('# '))}</{tag}>"
    (OUT/"evaluation_report.html").write_text(html+"</main></html>",encoding="utf-8")


def build():
    snap = load("snapshot.json")
    if snap["fingerprint"]!=fingerprint():
        raise SystemExit("Rerun local final evaluation after changes.")
    questions = {q["id"]:q for q in cases()}
    if not (OUT/"label_review.csv").exists():
        write("label_review.csv",[dict(id=q["id"],question=q["question"],documents=q["documents"],facts=q["facts"],status="",notes="") for q in questions.values()])
    responses = {r["id"]:r for r in snap["responses"]}
    for path in OUT.glob("*.live.json"):
        r = load(path.name)
        if r["fingerprint"]==snap["fingerprint"] or (r["kind"]=="API error" and r.get("question")==questions[r["id"]]["question"]):
            responses[r["id"]] = r
    responses = list(responses.values())
    claims,answers = review(responses,questions)
    m = metrics(snap,questions,responses,claims,answers)
    results,failures = [],[]
    for r in responses:
        q = questions[r["id"]]
        h = next((v for v in snap["rows"] if v["id"]==q["id"] and v["method"]=="Hybrid"),{})
        error = problem(q,r,h.get("hit"))
        if error:
            actual,cause,fix = error
            if (r.get("call") or {}).get("error")=="LengthFinishReasonError":
                cause,fix = "Output length limit reached","Test a smaller structured selection within the token cap."
            failures.append(dict(id=q["id"],question=q["question"],expected=q["behavior"],actual=actual,
                                 cause=cause,fix=fix,severity="High" if r["kind"]=="API error" or q["fallback"] else "Medium",retest="Yes"))
        call = r.get("call") or {}
        result = (error[0] if error else r.get("answer")) or "Awaiting generation"
        usage = r.get("token_usage") or {}
        results.append(dict(id=q["id"],question=q["question"],category=q["category"],split=q["split"],
            expected=q["behavior"],result=result,status="Failed" if error else "Passed" if r.get("passed") else "Pending review",
            kind=r["kind"],reason=r.get("reason"),answer=r.get("answer"),model=call.get("model"),api_error=call.get("error"),
            token_limit=call.get("output_limit",600) if call else None,
            retrieval_ms=r.get("retrieval_ms"),generation_ms=r.get("generation_ms") if call else None,
            ms=r.get("ms"),input_tokens=usage.get("input_tokens"),output_tokens=usage.get("output_tokens"),cost_usd=r.get("cost_usd"),
            links=len(r.get("checks",[])),valid_links=sum(r.get("checks",[])),
            sources=" ".join(h["metadata"]["source_url"] for h in r.get("retrieved_chunks",[]))))
    write("generation_results.csv",results)
    write("failure_analysis.csv",failures,"id question expected actual cause fix severity retest".split())
    save("performance_metrics.json",m)
    reports(m,results,failures)
