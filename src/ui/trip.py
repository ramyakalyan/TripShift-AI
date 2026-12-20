from src.ui.components import (S, st, heading, section, icon, e, money, dates, navigate,
                               stats, daytext, note, catalog, engine, graph)
from src.weather import SCENARIOS
from src.export import export_html

WEATHER = {"clear":"sun","light rain":"rain","heavy rain":"rain","snow":"snow",
           "extreme heat":"heat","cancellation":"cancel","unknown":"REVIEW"}
SYMBOLS = ["sunny","rainy_light","rainy_heavy","weather_snowy","device_thermostat","event_busy"]


def weather_strip(trip):
    with st.container(horizontal=True,vertical_alignment="center",horizontal_alignment="distribute"):
        st.subheader("Weather",anchor=False)
        scale = st.segmented_control("Temperature",["°C","°F"],default=S.get("scale","°C"),label_visibility="collapsed")
        S.scale = scale or "°C"

    def temp(t):
        if t is None:
            return "—"
        return f"{round(t*1.8+32 if S.scale=='°F' else t)}°"

    cards, sources = "", {}
    labels = {"simulation":"Simulated weather", "forecast":"Live forecast", "unavailable":"Forecast unavailable"}
    for day,w in trip.days.items():
        mode, kind = w["mode"],w["scenario"]
        sources[mode] = w
        data = ""
        if mode=="forecast":
            pop = w.get("precipitation_probability_max")
            probability = "—" if pop is None else f"{pop}%"
            data = f'<b>{temp(w.get("temperature_2m_max"))} &nbsp; {temp(w.get("temperature_2m_min"))}</b><div class="small">Precip. {probability}</div>'
        cards += f'<div><b>{daytext(day)}</b>{icon(WEATHER.get(kind,"cloud"),30)}{e(kind.title() if mode!="unavailable" else "Unavailable")}{data}</div>'
    st.html('<div class="weather">'+cards+'</div>')
    for mode,w in sources.items():
        if mode=="forecast":
            st.caption(f"Live forecast · [Open-Meteo]({w['source']}) · Retrieved {w['retrieved_at'].replace('T',' ').replace('+00:00',' UTC')} · {w['timezone']}")
        else:
            st.caption(labels[mode]+" · "+w.get("reason","Hypothetical conditions. No forecast temperatures or probabilities."))
    if "forecast" in sources:
        with st.expander("Daily precipitation & snowfall"):
            for d,w in trip.days.items():
                if w["mode"]=="forecast":
                    st.write(f"{daytext(d)} · {w['condition']} · {w['precipitation_sum']} mm precipitation · {w['snowfall_sum']} cm snow")


def agenda(slots):
    day = None
    html = ""
    for slot in slots:
        if slot["day"] != day:
            day = slot["day"]
            html += f'<div class="dayhead">{daytext(slot["date"])}</div>'
        name = e(slot["name"])
        if slot["sources"]:
            name = f'<a href="{e(slot["sources"][0])}" target="_blank" rel="noopener">{name}</a>'
        html += f'<div class="entry"><span class="time">{slot["period"].title()}</span><b>{name}</b><span class="small end">{slot["setting"].title()} · {money(slot["price"],slot["currency"])}</span></div>'
    st.html(f'<div class="panel">{html}</div>')


def dashboard(trip):
    p, report = trip.profile,trip.report
    st.html(f'<div class="banner {p.destination}"><div class="place">{icon("pin",17)} MY TRIP</div><div class="cityname">{p.destination}</div><div class="citymeta">{dates(p)}</div></div>')
    with st.container(horizontal=True,horizontal_alignment="distribute",vertical_alignment="center"):
        st.subheader("Trip overview",anchor=False)
        navigate("Edit Trip","Plan","editTrip",icon=":material/edit:")
    if report:
        m = report["metrics"]
        r = m["before"]
        before = report["costs"]["original"]
        stats([("explore","Trip Readiness",f'{r["percent"]:g}%',f'{r["resolved"]} of {m["planned"]} original stops',r["percent"]),
               ("cloud","Activities Impacted",m["impacted"],"Changes or review"),
               ("REPLACE","Alternatives Available",m["alternatives"],"Distinct options found"),
               ("wallet","Activity Budget",f"{p.currency} {p.budget:,.0f}" if p.budget is not None else "Not set",
                f'{before["unknown_count"]} stops without full pricing' if before["unknown_count"] else "Complete base prices")])
        st.caption("Readiness is the share of scheduled stops with no identified conflict. It doesn’t guarantee safety or availability.")
    weather_strip(trip)
    if report:
        n = m["impacted"]
        note(f"{n} of {m['planned']} planned activities need a change or a closer look." if n else
             "Your plan looks good under these conditions. Confirm hours before heading out.", bool(n))
    else:
        note("You’ve changed a scheduled stop. Review your updated itinerary below.")
    with st.container(horizontal=True):
        navigate("Rescue My Trip","Rescue My Trip","rescueCTA",True,icon=":material/route:")
        navigate("Ask TripShift","Ask TripShift","chatCTA")
    section("Your itinerary")
    if report:
        mode = st.segmented_control("Schedule",["Original plan","Revised plan"],default="Revised plan" if S.get("rescue_visible") else "Original plan",
                                    key=f"schedule{S.rev}",label_visibility="collapsed")
        agenda(report["revised" if mode=="Revised plan" else "original"])
    else:
        agenda(trip.current)


def comparison(trip):
    report, p = trip.report, trip.profile
    m = report["metrics"]
    a,b = m["before"],m["after"]
    section("Your revised plan")
    st.html(f'<div class="note">{icon("explore",26)}<div><b>Trip readiness &nbsp; {a["percent"]:g}% → {b["percent"]:g}%</b><br>{a["resolved"]} → {b["resolved"]} of {m["planned"]} stops resolved · Planning indicator only</div></div>')
    stats([(key,title,m[field],desc) for key,title,field,desc in [
        ("KEEP","Kept","retained","As planned"),("MOVE","Moved","rescheduled","Another day"),
        ("REPLACE","Replaced","replaced","New activities"),("REVIEW","Review","review","Confirm details")]])
    weather_strip(trip)
    section("Day by day")
    day = None
    rows = catalog()[0]
    for d in report["decisions"]:
        left,right,action = d["original"],d["revised"],d["action"]
        w = report["weather"][left["date"]]
        if day!=left["day"]:
            day=left["day"]
            st.html(f'<div class="dayhead">Day {day} · {daytext(left["date"])} <span class="small">{e(w["scenario"].title())}</span></div>')
        def cell(s,label):
            return f'<div><div class="small">{label} · {s["period"].title()}</div><b>{e(s["name"])}</b><div class="small">{daytext(s["date"])} · {s["setting"].title()}</div></div>'
        delta = money(d["difference"],p.currency) if d["difference"] is not None else "Unknown"
        st.html(f'<div class="panel"><div class="compare">{cell(left,"Original plan")}<div><span class="tag {action}">{icon(action,16)}{action.title()}</span></div>{cell(right,"Revised plan")}</div><div class="small" style="margin-top:12px">{e(d["reason"])} · Cost change {delta}</div></div>')
        with st.expander("Why this recommendation?"):
            st.write(f"{w['mode'].title()} · {w['scenario'].title()} · {right['setting'].title()} activity")
            row = rows.get(right["id"])
            if row:
                st.write(row["description"])
                st.caption(f"Category · {row['category'].title()}  |  Your interests · {', '.join(p.interests) or 'Any'}  |  Setting preference · {p.preference}")
                if p.children:
                    st.write("Family information · "+row["family_friendliness"])
                if p.accessibility:
                    st.write("Access · "+row["accessibility"])
            if d.get("explanation"):
                st.markdown(d["explanation"])
            st.caption(" ".join(d["uncertainty"]))
            for url in dict.fromkeys(left["sources"]+right["sources"]):
                st.markdown(f"[Official source · {url.split('/')[2]}]({url})")
    cost = report["costs"]
    section("Activity costs")
    def subtotal(key):
        t = cost[key]
        return ("Unknown" if t["unknown_count"]==m["planned"] else money(t["known"],p.currency),
                f'{t["unknown_count"]} unpriced stops')
    stats([("wallet","Original known",*subtotal("original")),("wallet","Revised known",*subtotal("revised")),
           ("REPLACE","Estimated change",money(cost["difference"],p.currency),"Full trip"),
           ("explore","Remaining",money(cost["revised"]["remaining"],p.currency),"Activity budget only")])
    if cost["revised"]["known_over_budget"]:
        st.warning("Known admission costs already exceed your activity budget.")
    st.caption("Estimates cover your party’s base admission. Unpriced stops are excluded from known subtotals. No savings are assumed.")
    with st.container(horizontal=True):
        st.download_button("Download revised itinerary",export_html(p.destination+" · Revised trip",report),
                           file_name=p.destination.lower()+"-itinerary.html",mime="text/html",icon=":material/download:",type="primary",on_click="ignore")
        navigate("Ask TripShift about this plan","Ask TripShift","discuss")


def rescue_page(trip):
    p = trip.profile
    heading("Change the weather. Keep the adventure.","Explore how your itinerary adapts when plans change.")
    st.caption(f"{p.destination} · {dates(p)}")
    active = any(w["mode"]=="simulation" for w in trip.days.values())
    modes = ["Live Forecast","Simulate a Disruption"]
    with st.container(key="conditionsBox"):
        mode = st.segmented_control("Weather mode",modes,default=modes[int(active)],key=f"mode{S.rev}",label_visibility="collapsed")
        if not mode:
            st.info("Choose a weather mode.")
            return
        if mode==modes[1]:
            scenario_key = f"scenario{S.rev}"
            current = S.setdefault(scenario_key,next((w["scenario"] for w in trip.days.values() if w["mode"]=="simulation" and w["scenario"]!="clear"),"clear" if active else "heavy rain"))
            with st.container(horizontal=True,key="scenarios",gap="small"):
                for kind, symbol in zip(SCENARIOS,SYMBOLS):
                    if st.button(kind.title(),key="sim"+kind,icon=f":material/{symbol}:",type="primary" if current==kind else "secondary"):
                        S[scenario_key]=kind
                        st.rerun()
            days = list(range(1,len(p.dates)+1))
            existing = [i for i,w in enumerate(trip.days.values(),1) if w["scenario"]==current]
            chosen = st.pills("Affected days",days,selection_mode="multi",default=days if current=="clear" else existing or days,
                              format_func=lambda i:f"Day {i} · {p.dates[i-1]:%b %d}",key=f"affected{S.rev}{current}")
            st.caption("Simulation only · All unselected days are clear. No live conditions are implied.")
        else:
            st.caption("Open-Meteo · Forecasts cover up to 16 days. Dates outside the window will require review.")
        ai = st.toggle("Add AI explanations",value=False)
        if ai:
            st.caption("Up to two free attempts per replacement. Your local plan still works if AI is unavailable.")
        if st.button("Rescue My Trip",key="runRescue",type="primary",icon=":material/route:"):
            if mode==modes[1] and not chosen:
                st.warning("Select at least one day.")
            else:
                from copy import deepcopy
                candidate = deepcopy(trip)
                with st.status("Checking your itinerary…",expanded=True) as status:
                    if mode==modes[1]:
                        candidate.set_weather("simulation",overrides={i:current for i in chosen})
                    else:
                        candidate.set_weather("forecast")
                    status.update(label="Finding suitable alternatives…")
                    candidate.plan(engine(),graph() if ai else None)
                    status.update(label="Your revised plan is ready",state="complete",expanded=False)
                S.tripshift_session = candidate
                S.rescue_visible = True
                S.rev+=1
                st.rerun()
    if S.get("rescue_visible") and trip.report:
        st.caption("Last completed plan · Apply changes above to update this comparison.")
        comparison(trip)
    else:
        section("Original plan")
        if trip.report:
            agenda(trip.report["original"])
        else:
            agenda(trip.current)
