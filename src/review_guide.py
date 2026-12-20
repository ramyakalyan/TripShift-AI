"""Read-only AI review companion for the frozen Phase 8 cases. No model client."""
import hashlib
import json
import re
from html import escape
from urllib.parse import urlsplit

from src.evaluation import ROOT, OUT, load, read
from src.reviews import OPTIONS, tasks

CORPUS = ROOT/"data/processed/travel_documents.json"
SNAPSHOT = {
    CORPUS:"47D757E708D8FE4BA0D186A085777870B3F60E22833F04762F4106B9E95BED76",
    OUT/"generation_results.csv":"B1195A77E002688DACD02B3B5F6A35219B8CE2858F5616EB1D19C12FC8BB8646",
    OUT/"test_questions.csv":"7923D6C1216FE2133022F62795059BA2D354F77F65A675AC38766EBC76A2216F",
}
RULES = {
    "Q13":"Destination inventory in the saved corpus",
    "Q14":"Destination inventory in the saved corpus",
    "Q15":"Booking boundary in src/graph.py · suggestions only",
    "Q16":"No documented queue guarantee in the two aquarium records",
    "Q17":"Forecast window in src/weather.py · up to 16 days",
    "Q19":"Simulated rain rule in src/memory.py and src/disruption.py",
    "Q20":"Fabrication refusal in src/graph.py",
    "Q21":"Adult admission scope in src/metadata_filters.py · party sizes and ages unspecified",
}


def catalog():
    docs = {d["document_id"]:d for d in json.loads(CORPUS.read_text("utf8"))}
    queries = {q["id"]:q for q in read("test_questions.csv")}
    replies = {q["id"]:q for q in read("generation_results.csv")}
    current = all(hashlib.sha256(path.read_bytes()).hexdigest().upper()==digest
                  for path,digest in SNAPSHOT.items())
    advice = load("ai_suggestions.json") if current else {}
    return docs,queries,replies,advice


def details(d):
    lines = [d["description"],"Setting · "+d["setting"]]
    for field,label in [("family_friendliness","Family"),("age_restrictions","Admission rules")]:
        if d[field]!="unknown":
            lines.append(label+" · "+d[field])
    for field,label in [("adult_price","Adult"),("child_price","Child")]:
        value=d[field]
        lines.append(label+" · "+(d["currency"]+" "+value if value!="unknown" else "unknown"))
    return lines


def guide(group,item,data):
    docs,queries,replies,advice = data
    code = item["id"]
    response = replies[code]
    proposal = advice.get(item["key"])
    if proposal and (proposal["id"]!=code or proposal["rating"] not in OPTIONS[group]):
        proposal = None
    if group=="Expected documents":
        refs = item["documents"].split()
    elif group=="Claims":
        refs = [k for k,d in docs.items() if d["source_url"]==item["source_url"]]
    else:
        refs = [k for k,d in docs.items() if d["source_url"] in item["answer"]]
    rule = RULES.get(code,"")
    if code in ("Q13","Q14"):
        rule += " · "+", ".join(sorted({d["destination"] for d in docs.values()}))
    kind = response["kind"]
    actual = item.get("answer") or response["answer"]
    label = {"Live":"Generated answer","Fallback":"Local fallback","Memory":"Local follow-up",
             "API error":"No generated answer · provider request failed",
             "Pending":"No generated answer · generation was not run"}[kind]
    return dict(suggestion=proposal,refs=refs,extra=proposal["extra"].split() if proposal else [],
                query=queries[code],rule=rule,label=label,actual=actual if kind in ("Memory","Live","Fallback") else "")


def format_answer(text,docs):
    html = escape(text)
    for d in docs.values():
        url = d["source_url"]
        if urlsplit(url).scheme=="https":
            safe=escape(url)
            html = re.sub(r"\[(\d+)\]\("+re.escape(safe)+r"\)",lambda m:f'<a href="{safe}">[{m[1]}]</a>',html)
    return re.sub(r"\*\*(.+?)\*\*",r"<b>\1</b>",html).replace("\n","<br>")


def html_report(data):
    docs=data[0]
    body = ["""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>TripShift AI · Review guide</title>
<style>
body{background:#f5f5f7;color:#102a43;font:16px/1.52 system-ui;margin:32px auto;padding:0 16px;max-width:900px}
article{background:white;border-radius:20px;margin:20px 0;border:1px solid #e8e9ed;padding:clamp(16px,4vw,32px);overflow-wrap:anywhere}
a,h4{color:#006763}small{color:#565f6b}h1,h2,h3{letter-spacing:-.03em}aside{background:#e8f5f3;padding:16px;border-radius:14px}
.warn{color:#824509}pre{white-space:pre-wrap;font:inherit}nav a{display:inline-block;margin:4px 10px 4px 0}
@media print{article{break-before:page} nav{display:none}}
</style><body><h1>TripShift AI · Review guide</h1>
<p>Phase 8 · 34 AI-assisted suggestions. No human decisions are saved here. Confirm or override each in Behind the AI → Review AI Answers.</p>
<p>High confidence means direct evidence or a clear product boundary. Medium means the scope or conditions need interpretation. These are judgments, not calibrated probabilities. The evidence comes from saved summaries and retrieved excerpts. Links open the official pages, which may have changed.</p>
<nav><a href="#Claims">5 claims</a><a href="#Expected">27 document sets</a><a href="#Answer">2 relevance ratings</a></nav>
<nav>Check the document sets for <a href="#Expected-Q05">rain</a><a href="#Expected-Q07">age six</a><a href="#Expected-Q11">indoor activities</a><a href="#Expected-Q21">family budget</a></nav>"""]
    for group in OPTIONS:
        slug=group.split()[0]
        body.append(f'<h2 id="{slug}">{group}</h2>')
        for i,item in enumerate(tasks(group),1):
            v=guide(group,item,data)
            s=v["suggestion"]
            if not s:
                raise ValueError("Source or task changed. Review the recommendations again.")
            q=v["query"]
            code=item["id"]
            anchor=slug+"-"+code+("-"+str(i) if group=="Claims" else "")
            body.append(f'<article id="{anchor}"><small>{group} · {i} · {code}</small><h3>{escape(item["question"])}</h3>')
            if q["prior_context"]:
                body.append(f'<p>{escape(q["prior_context"])} · {escape(q["preferences"])}</p>')
            body.append(f'<h4>{v["label"]}</h4>')
            if v["actual"]:
                body.append(f'<p>{format_answer(v["actual"],docs)}</p>')
            if "claim" in item:
                body.append(f'<h4>Claim</h4><p>{escape(item["claim"])}</p>')
            rating = s["rating"]+(" / 2" if group=="Answer relevance" else "")
            if s["support"]:
                rating += " · Citation support "+s["support"]
            body.append(f'<aside><b>AI suggestion · {escape(rating)}</b> · {s["confidence"]} confidence<br>{escape(s["reason"])}</aside>')
            if s["flag"]:
                body.append(f'<p class="warn"><b>Check</b> · {escape(s["flag"])}</p>')
            body.append("<h4>Evidence</h4>")
            if v["rule"]:
                body.append(f'<p>{escape(v["rule"])}</p>')
            if group=="Expected documents" and not v["refs"]:
                body.append("<p>Expected document set is empty.</p>")
            if "excerpt" in item:
                body.append(f'<pre>{escape(item["excerpt"])}</pre>')
            for ref in v["refs"]+v["extra"]:
                doc = docs[ref]
                prefix = "Context only · " if ref in v["extra"] else ""
                body.append(f'<p>{prefix}<a href="{escape(doc["source_url"])}">{ref} · {escape(doc["title"])}</a> · {doc["retrieval_date"]}<br>')
                if "excerpt" not in item:
                    body.append("<br>".join(map(escape,details(doc))))
                body.append("</p>")
            body.append("</article>")
    return "".join(body)+"</body></html>"


if __name__=="__main__":
    (OUT/"assisted_review.html").write_bytes(html_report(catalog()).encode("utf8"))
