"""Report measured development and runtime outcomes without making network calls."""
import json
from html import escape
from src.evaluation import OUT, load, avg, read, write, timing
from src.evaluation_report import pct, fmt


def results():
    dev = load("phase9/development.json")
    old = load("performance_metrics.json")
    current = load("phase9/runtime.json")["requests"]
    attempts = [a for r in current for a in r["attempts"]]
    answers = [r for r in current if not r["fallback"] and r["model"]]
    links = [x for r in answers for x in r["checks"]]
    excerpts = [r for r in current if r["retrieval_only"] and r["checks"] and all(r["checks"])]
    prev = [r for r in read("generation_results.csv") if r["model"]]
    a,b = dev["methods"]["Before"],dev["methods"]["Repaired hybrid"]
    data = []

    def add(label,x,y,n,kind="rate"):
        if x is None or y is None:
            return
        if kind=="rate":
            before,after,delta = f"{x:.2%}",f"{y:.2%}",f"{(y-x)*100:+.2f} pp"
        elif kind=="ms":
            before,after,delta = fmt(x),fmt(y),f"{y-x:+.2f} ms"
        else:
            before,after,delta = f"{x:.3f}",f"{y:.3f}",f"{y-x:+.3f}"
        data.append({"Measure":label,"Before":before,"After":after,"Change":delta,"Sample":n})
    for k,label in [("precision","Precision@5"),("recall","Recall@5"),("hit","Hit@5"),("mrr","MRR@5"),("ms","Mean search")]:
        add(label,a[k],b[k],str(a["recall_n" if k=="recall" else "n"])+" dev","value" if k=="mrr" else "ms" if k=="ms" else "rate")
    add("Correct refusals",dev["fallback_before"],dev["fallback_after"],str(dev["negative_n"])+" dev")
    add("False refusals",dev["false_before"]/a["n"],dev["false_after"]/b["n"],str(a["n"])+" dev")
    add("Valid AI links",old["valid"],avg(links),f"{old['links']} → {len(links)} links")
    add("AI answer latency",old["latency"]["Live"]["average"],avg(r["ms"] for r in answers),f"{old['live']} → {len(answers)} answers","ms")
    add("Model success",old["live"]/old["calls"],len(answers)/len(attempts) if attempts else None,f"{old['calls']} → {len(attempts)} calls")
    counts = {"Model attempts":len(attempts),"Validated model responses":len(answers),"Failed attempts":len(attempts)-len(answers),
              "Rate limits":sum(a["status"]=="rate_limited" for a in attempts),
              "Truncations":sum(a["status"]=="truncated" for a in attempts),
              "Retrieval only":len(excerpts),"Requests with usable output":len(answers)+len(excerpts),
              "User requests":len(current)}
    return dict(comparison=data,counts=counts,latency=timing(r["ms"] for r in answers),
                end_user=timing(r["ms"] for r in current),routes=load("phase9/runtime.json")["routes"],
                source_only=timing(r["ms"] for r in excerpts),
                before_errors={k:sum(r["api_error"]==k for r in prev) for k in ("429","LengthFinishReasonError")},
                semantic_first=dev["methods"]["Semantic first"])


def export():
    data = results()
    write("phase9/comparison.csv",data["comparison"])
    (OUT/"phase9/reliability.json").write_text(json.dumps(data,indent=2),encoding="utf8")


def report_html(metrics):
    d = results()
    text = (OUT/"evaluation_report.html").read_text("utf8")
    head = text.split("<main>")[0]+"<main>"
    body = text.split("<main>")[1]
    rows = "".join("<p>"+escape(" · ".join(r.values()))+"</p>" for r in d["comparison"])
    rows += "".join(f"<p>{k} · {v}</p>" for k,v in d["counts"].items())
    return (head+"<h1>TripShift AI · Phase 9</h1><h2>Before and after</h2><p>Paired development results with provisional labels. Live samples differ. pp means percentage points.</p>"+rows+
            f"<p>Mean across all user requests · {fmt(d['end_user']['average'])}. Retrieval only · {fmt(d['source_only']['average'])}.</p>"
            "<h2>Published human review · Phase 8 answers</h2>"
            f"<p>Reviewed {metrics['reviewed']}/{metrics['claims']} claims · faithfulness {pct(metrics['faithfulness'])} · citation support {pct(metrics['support'])} · coverage {pct(metrics['coverage'])}</p>"
            f"<p>{metrics['labels']} approved label sets · relevance {metrics['relevance'] if metrics['relevance'] is not None else 'Pending'} / 2 on {metrics['relevance_n']} reviews</p>"
            "<h2>Original Phase 8 snapshot · historical values below</h2>"+body).encode("utf8")


if __name__=="__main__":
    export()
