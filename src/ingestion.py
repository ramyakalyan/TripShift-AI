"""Build the Phase 2 corpus from reviewed, page-level notes. No network calls."""
import argparse
import csv
import json
import re
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/reviewed_sources.json"
OUT = ROOT / "data/processed"
UNKNOWN = "unknown"
FIELDS = ("family_friendliness", "age_restrictions", "adult_price", "child_price",
          "duration", "opening_hours", "accessibility")
PLACES = {"VAN": ("Vancouver", "Canada", "CAD"), "MIA": ("Miami", "USA", "USD")}
WEATHER = {"indoor": "Candidate for rain or heat",
           "mixed": "Check which sections are sheltered before relying on this option",
           "outdoor": "Weather-exposed. Prefer dry, mild conditions"}
HOSTS = set("""vancouver.ca www.destinationvancouver.com vanaqua.org
www.vanartgallery.bc.ca museumofvancouver.ca granvilleisland.com
www.miamichildrensmuseum.org www.frostscience.org www.pamm.org www.zoomiami.org
museumofmiami.org vizcaya.org www.miamidade.gov www.miamiandbeaches.com""".split())


class VisibleText(HTMLParser):
    """Read selected page fragments, skipping non-content blocks."""
    def __init__(self):
        super().__init__()
        self.hidden = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"img", "input", "br", "hr", "link", "meta", "source", "wbr"}:
            return
        attr = dict(attrs)
        labels = " ".join(attr.get(k) or "" for k in ("class", "id", "role"))
        if self.hidden or tag in {"script", "style", "nav", "aside", "footer", "form",
                                  "noscript", "template", "svg"} or re.search(
                r"\b(ad|ads|advertisement|menu|navigation|cookie-banner)\b", labels, re.I):
            self.hidden.append(tag)

    def handle_endtag(self, tag):
        if tag in self.hidden:
            del self.hidden[len(self.hidden) - 1 - self.hidden[::-1].index(tag):]

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean(value):
    parser = VisibleText()
    parser.feed(value)
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def unique(values):
    return list(dict.fromkeys(values))


def build(raw):
    docs, manifest, groups = [], [], {}
    seen_urls, seen_ids, seen_text = set(), set(), set()
    for item in raw["pages"]:
        row = {k: clean(v) for k, v in item.items()}
        url, did, aid = row["source_url"], row["document_id"], row["activity_id"]
        link = urlsplit(url)
        if (link.scheme != "https" or link.netloc not in HOSTS or not link.path.strip("/")
                or url in seen_urls or did in seen_ids or row["description"] in seen_text
                or not all(row.values()) or date.fromisoformat(row["retrieval_date"]) > date.today()):
            raise ValueError(f"Review invalid or duplicate source {did}: {url}")
        seen_urls.add(url)
        seen_ids.add(did)
        seen_text.add(row["description"])
        city, country, currency = PLACES[aid[:3]]
        activity = dict(activity_id=aid, name=row["name"], destination=city, country=country,
                        category=row["category"], setting=row["setting"],
                        weather_suitability=WEATHER[row["setting"]],
                        weather_basis="inferred from editorial setting", currency=currency)
        group = groups.setdefault(aid, [])
        if group and any(group[0][k] != v for k, v in activity.items()):
            raise ValueError(f"Inconsistent activity metadata for {aid}")
        facts = {k: row.get(k, UNKNOWN) for k in FIELDS}
        lines = [f"# {row['name']} ({city}, {country})", f"## {row['title']}", row["description"]]
        for key, value in facts.items():
            if value != UNKNOWN:
                unit = f" ({currency})" if key.endswith("_price") else ""
                lines.append(f"{key.replace('_', ' ').capitalize()}{unit}: {value}")
        doc = {**activity, **row, **facts, "text": "\n".join(lines)}
        group.append(doc)
        docs.append(doc)
        manifest.append({k: doc[k] for k in ("document_id", "activity_id", "name", "source_url",
                                             "retrieval_date", "title", "anchor")})
        manifest[-1].update(domain=link.hostname, status="reviewed", reason="")

    for failure in raw["failed"]:
        if failure["source_url"] in seen_urls:
            raise ValueError("URL cannot be both verified and failed")
        manifest.append(dict(**failure, status="failed", domain=urlsplit(failure["source_url"]).hostname))

    activities = []
    for group in groups.values():
        first = group[0]
        result = {k: first[k] for k in ("activity_id", "name", "destination", "country", "category",
                                       "setting", "weather_suitability", "weather_basis", "currency")}
        for key in ("document_id", "source_url", "retrieval_date", "description", *FIELDS):
            values = unique(d[key] for d in group if d[key] != UNKNOWN)
            if len(values) > 1 and key in {"adult_price", "child_price", "opening_hours"}:
                raise ValueError(f"Resolve competing {key} for {first['name']}")
            sep = " | " if key in {"document_id", "source_url", "retrieval_date"} else " "
            result[key] = sep.join(values) or UNKNOWN
        activities.append(result)
    return activities, docs, manifest


def summary(rows, docs, manifest):
    domains = {urlsplit(d["source_url"]).hostname for d in docs}
    failed = [m for m in manifest if m["status"] == "failed"]
    dates = sorted({d["retrieval_date"] for d in docs})
    lines = ["# TripShift AI corpus", "", "Reviewed on " + ", ".join(dates) + ".", "",
             f"{len(docs)} verified pages from {len(domains)} official domains cover "
             f"{len(rows)} distinct activities. {len(failed)} failed page(s) excluded.", "",
             "|Destination|Activities|Indoor|Outdoor|Mixed|Pages|", "|---|---:|---:|---:|---:|---:|"]
    for city in ["Vancouver", "Miami", "Total"]:
        counts = Counter(r["setting"] for r in rows if city in ("Total", r["destination"]))
        pages = sum(city in ("Total", d["destination"]) for d in docs)
        lines.append(f"|{city}|{sum(counts.values())}|{counts['indoor']}|{counts['outdoor']}|"
                     f"{counts['mixed']}|{pages}|")
    lines += ["", "## Missing fields per activity", "", "|Field|Unknown|", "|---|---:|"]
    for field in FIELDS:
        lines.append(f"|{field}|{sum(r[field] == UNKNOWN for r in rows)}|")
    lines += ["", "Partial values count as present. Read scope and age qualifiers before using prices, "
              "durations or hours. Unknown does not mean free, unrestricted or inaccessible.",
              "", "## Failed attraction pages", ""]
    lines += [f"- <{m['source_url']}> — {m['reason']}" for m in failed] or ["None."]
    lines += ["", "## Five cleaned examples", ""]
    for r in rows[:1] + rows[5:6] + rows[12:14] + rows[-2:-1]:
        links = " ".join(f"[{d['document_id']}]({d['source_url']})" for d in docs
                         if d["activity_id"] == r["activity_id"])
        lines += [f"### {r['name']} · {r['destination']} · {r['setting']}", "",
                  r["description"] + " " + links, ""]
    lines += ["## Source register", "", "Each link identifies a reviewed page. Setting and weather "
              "labels are editorial. See [data dictionary](data_dictionary.md) for refresh steps.", ""]
    lines.extend(f"- {d['document_id']} [{d['name']}]({d['source_url']}) — {d['title']}" for d in docs)
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-html", type=Path, help="Check manually saved TSxxx.html files")
    args = parser.parse_args()
    raw = json.loads(RAW.read_text(encoding="utf-8-sig"))
    rows, docs, manifest = build(raw)
    if args.check_html:
        failures = 0
        for doc in docs:
            file = args.check_html / (doc["document_id"] + ".html")
            if not file.exists():
                status = "missing"
            elif doc["anchor"].casefold() not in clean(file.read_text(encoding="utf-8-sig")).casefold():
                status = "anchor changed"
            else:
                status = "anchor found, review facts"
            print(file.name, status, doc["source_url"])
            failures += status != "anchor found, review facts"
        raise SystemExit(int(bool(failures)))
    OUT.mkdir(parents=True, exist_ok=True)
    for name, records in [("activities", rows), ("source_manifest", manifest)]:
        with (OUT / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    (OUT / "travel_documents.json").write_text(
        json.dumps(docs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report = summary(rows, docs, manifest)
    (ROOT / "docs/corpus_summary.md").write_text(report, encoding="utf-8")
    print(report.split("## Source register")[0])


if __name__ == "__main__":
    main()
