from datetime import date, timedelta
from src.ui.components import S, st, heading, section, begin, catalog, navigate
from src.itinerary import paste, PERIODS
from src.traveler_profile import Entry, TravelerProfile
from src.sample_trips import sample
from src.weather import forecast, simulate

INTERESTS = ["Nature","Museums","Family activities","Cultural experiences","Outdoor adventures",
             "Educational experiences","Budget-friendly activities","Indoor experiences"]


def planner(trip):
    p = trip.profile
    heading("Edit your trip" if p else "Plan your trip", "Start with the essentials. You can change your plans anytime.")
    draft = S.setdefault("draft", {})
    def field(label, widget, default, *args, id=None, **kwargs):
        key = id or label
        value = draft.get(key, default)
        if widget in (st.selectbox, st.radio):
            kwargs.update(index=args[0].index(value))
        elif widget in (st.pills, st.multiselect):
            kwargs["default"] = value
        else:
            kwargs["value"] = value
        widget_key = f"draft_{S.rev}_{key}"
        # Persist drafts separately so leaving this view does not discard edits.
        if widget_key in S:
            draft[key] = S[widget_key]
        draft[key] = widget(label, *args, key=widget_key, **kwargs)
        return draft[key]

    with st.container(key="profileBox"):
        st.subheader("Where are you going?", anchor=False)
        dest, left, right = st.columns([1.25,1,1])
        with dest:
            city = field("Destination",st.selectbox,p.destination if p else "Vancouver",["Vancouver","Miami"])
        with left:
            start = field("Start date",st.date_input,p.start if p else date.today())
        with right:
            end = field("End date",st.date_input,p.end if p else date.today()+timedelta(days=4))
        valid = start and end and 1 <= (end-start).days+1 <= 90
        if not valid:
            st.warning("Choose an end date on or after your start date, up to 90 days.")
        section("Who’s traveling?")
        left,right = st.columns(2)
        with left:
            adults = field("Adults",st.number_input,p.adults if p else 1,min_value=1,step=1)
        with right:
            kids = field("Children",st.number_input,p.children if p else 0,min_value=0,max_value=20,step=1)
        ages = []
        if kids:
            cols = st.columns(min(kids,4))
            for i in range(kids):
                with cols[i%len(cols)]:
                    ages.append(field(f"Child {i+1} age",st.number_input,p.ages[i] if p and i<p.children else 6,min_value=0,max_value=17))
        section("What do you enjoy?")
        labels = {name.casefold():name for name in INTERESTS}
        original = [labels.get(i.casefold(),i.capitalize()) for i in p.interests] if p else []
        options = list(dict.fromkeys(INTERESTS + original))
        choices = field("Interests",st.pills,original,options,selection_mode="multi",label_visibility="collapsed")
        a,b = st.columns(2)
        with a:
            pref = field("Preferred setting",st.selectbox,p.preference if p else "either",["either","indoor","outdoor"],format_func=str.title)
        with b:
            access = field("Access needs",st.multiselect,list(p.accessibility) if p else [],["wheelchair","accessible parking","sensory","accessible washroom"])
        section("Activity budget")
        currency = "CAD" if city=="Vancouver" else "USD"
        same = p and city==p.destination
        budget = field(f"Budget in {currency} · optional",st.number_input,float(p.budget) if same and p.budget is not None else None,
                       min_value=0.,step=25.,placeholder="No spending limit")
        st.caption("For the whole party’s activities. Travel, lodging and meals are separate.")
    with st.container(key="stopsBox"):
        st.subheader("Your itinerary",anchor=False)
        modes = ["Select activities","Paste a plan","Sample itinerary"]
        method = field("Input method",st.radio,modes[1] if same else modes[0],modes,id=city+"method",horizontal=True,label_visibility="collapsed")
        entries = []
        if method == modes[2]:
            _, template, _ = sample(city)
            entries = list(template.original)
            st.caption("Five days of activities, starting on your chosen date.")
            for item in entries:
                st.text(f"Day {item.day} · {item.period.title()} · {item.name}")
        elif method == modes[1]:
            text = "\n".join(f"{s.day} | {s.period} | {s.name}" for s in p.original) if same else ""
            raw = field("One activity per line · omit personal details",st.text_area,text,id=city+"paste",height=155,
                        placeholder="1 | morning | Stanley Park\n2 | afternoon | Science World" if city=="Vancouver" else "1 | morning | Crandon Park\n2 | afternoon | Zoo Miami")
            st.caption("Use day number, morning / afternoon / evening, then activity. Unknown places will need review.")
        elif valid:
            names = [a["name"] for a in catalog()[0].values() if a["destination"]==city]
            count = city+"rows"
            draft.setdefault(count, 1)
            for i in range(draft[count]):
                a,b,c = st.columns([1.2,1.1,2])
                key = city+str(i)
                with a:
                    options = list(range(1,(end-start).days+2))
                    if draft.get(key+"day") not in options:
                        draft[key+"day"] = min(i+1, len(options))
                    day = field("Day",st.selectbox,1,options,id=key+"day",format_func=lambda n:f"Day {n} · {(start+timedelta(days=n-1)):%b %d}")
                with b:
                    period = field("Time",st.selectbox,"morning",list(PERIODS),id=key+"period",format_func=str.title)
                with c:
                    name = field("Activity",st.selectbox,"Choose an activity",["Choose an activity"]+names,id=key+"name")
                if name in names:
                    entries.append(Entry(day=day,period=period,name=name))
            with st.container(horizontal=True):
                if st.button("Add activity",icon=":material/add:"):
                    draft[count]+=1
                    st.rerun()
                if draft[count]>1 and st.button("Remove last"):
                    draft[count]-=1
                    st.rerun()
    if valid and st.button("Save trip" if p else "Create my trip",type="primary"):
        try:
            if method == modes[1]:
                entries = paste(raw,start)
            if not entries:
                st.warning("Add at least one activity to your plan.")
                return
            if any(s.day > (end-start).days+1 for s in entries):
                st.warning("Extend the trip dates to include every activity.")
                return
            if len({(s.day,s.period) for s in entries})!=len(entries):
                st.warning("Two activities share a time slot. Choose different times.")
                return
            profile = TravelerProfile(destination=city,start=start,end=end,currency=currency,budget=budget,
                adults=adults,ages=ages,interests=choices,preference=pref,accessibility=access,original=entries)
        except ValueError:
            st.warning("Check the day, period and activity on each line. Use one activity per time slot.")
            return
        with st.spinner("Checking the local forecast…"):
            days = trip.days if same and start==p.start and end==p.end else forecast(profile)
        begin(trip,profile,days)
