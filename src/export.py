"""Portable HTML. Pass the returned bytes to st.download_button with mime='text/html'."""
from html import escape
from pathlib import Path
from urllib.parse import urlsplit


def esc(value):
    return escape(str(value))


def link(url, label):
    if urlsplit(url).scheme != "https":
        return ""
    return f'<a href="{esc(url)}">{esc(label)}</a>'


def export_html(title, report):
    m, costs = report["metrics"], report["costs"]
    currency = costs["original"]["currency"]
    party = report["party"]

    def money(value):
        return "Unknown" if value is None else f"{currency} {value:,.2f}"

    def cell(slot):
        links = " ".join(link(u, f"Source {i}") for i, u in enumerate(slot["sources"], 1))
        return (f'<strong>{esc(slot["name"])}</strong><br>{slot["date"]} · {slot["period"]}<br>'
                f'{slot["setting"]} · {money(slot["price"])}<br>{links}')

    def readiness(key):
        r = m[key]
        return f'{r["resolved"]}/{r["total"]} ({r["percent"]}%)' if r["total"] else "No stops"

    html = [f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title>
<style>
body{{max-width:1020px;margin:auto;padding:4%;font:16px/1.5 system-ui;color:#153545}}
header{{background:#073b4c;color:white;padding:22px;border-radius:12px}}
h1{{margin:4px 0}} h2,a,b{{color:#00695c}}table{{border-collapse:collapse;width:100%}}
td,th{{vertical-align:top;text-align:left;padding:12px;border-bottom:1px solid #bfd7da}}
th{{background:#e3f5f2}}small{{display:block;color:#486477}}tr{{break-inside:avoid}}
@media(max-width:620px){{td,th{{display:block}}thead{{display:none}}td:before{{content:attr(data-label);display:block;color:#586470}}}}
</style><body><header>TRIPSHIFT AI &nbsp; / &nbsp; RESCUE MY TRIP<h1>{esc(title)}</h1>
Trip readiness &nbsp; {readiness("before")} → {readiness("after")}</header>
<p>{esc(party['destination'])} · Adults {party['adults']} · Children {len(party['ages'])}
{(' · Ages '+', '.join(map(str, party['ages']))) if party['ages'] else ''}</p>
<p>{m['planned']} planned · {m['impacted']} affected or uncertain · {m['retained']} kept ·
{m['rescheduled']} moved · {m['replaced']} replaced · {m['review']} to review · {m['alternatives']} distinct alternatives</p>
<h2>Daily conditions</h2>"""]
    for day, w in report["weather"].items():
        info = f"{day} · {w['mode'].upper()} · {w['scenario']}"
        if w.get("period"):
            info += " ("+w["period"]+" only)"
        if w["mode"] == "forecast":
            info += (f" · {w['condition']} · {w['temperature_2m_min']}–{w['temperature_2m_max']} °C"
                     f" · precipitation {w['precipitation_probability_max']}%, {w['precipitation_sum']} mm"
                     f" · snowfall {w['snowfall_sum']} cm · {w['timezone']} · retrieved {w['retrieved_at']}")
        html.append(f"<div>{esc(info)} {esc(w.get('reason',''))} {link(w['source'],'Open-Meteo') if w.get('source') else ''}</div>")
    html.append("<h2>Plan changes</h2><table><thead><tr><th>Original</th><th>Revised</th><th>Decision and cost change</th></tr></thead><tbody>")
    for d in report["decisions"]:
        html.append(f"""<tr><td data-label="Original">{cell(d['original'])}</td>
<td data-label="Revised">{cell(d['revised'])}</td>
<td><b>{d['action']}</b> · {money(d['difference'])}<br>{esc(d['reason'])}
<small>{esc(' '.join(d['uncertainty']))}</small></td></tr>""")
    html.append(f"</tbody></table><h2>Activity budget</h2><p>Budget {money(costs['budget'])}</p>")
    for key in ("original", "revised"):
        t = costs[key]
        subtotal = money(t["known"]) if t["unknown_count"] < m["planned"] else "No complete prices"
        html.append(f"<p>{key.title()} · Known subtotal {subtotal} · Unpriced stops {t['unknown_count']} · Total {money(t['total'])} · Remaining {money(t['remaining'])}</p>")
        if t["known_over_budget"]:
            html.append("<strong>Known admissions already exceed the activity budget.</strong>")
    html.append(f"""<p>Estimated change {money(costs['difference'])}</p>
<small>Unknown admission is excluded from subtotals. Estimates cover base admission for the party.
Review items remain provisional. Confirm age rules, fees, hours, accessibility, holidays and availability.
Readiness counts resolved slots, not safety or forecast confidence. Simulations are hypothetical.
No reservations have been made.</small></body></html>""")
    return "\n".join(html).encode("utf-8")


if __name__ == "__main__":
    from src.retrieval import Retriever
    from src.sample_trips import SAMPLES, sample
    from src.memory import TripSession
    engine = Retriever()
    for city in SAMPLES:
        title, profile, days = sample(city)
        trip = TripSession()
        trip.new_trip(profile, days)
        result = trip.plan(engine)
        path = Path(__file__).resolve().parents[1] / "docs" / f"{city.lower()}_rescue.html"
        path.write_bytes(export_html(title, result))
        print(city, result["metrics"], result["costs"])
        for d in result["decisions"]:
            o, r = d["original"], d["revised"]
            print(o["day"], o["period"], o["name"], d["action"], r["name"], r["day"], r["price"])
        print(trip.ask("Which of these attractions are free?", engine))
