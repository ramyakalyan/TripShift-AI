from src.ui.components import S, begin, e, icon, navigate, section, start, st
from src.ui.theme import ROOT

PAGES = ["Home","My Trip","Rescue My Trip","Ask TripShift","Behind the AI"]


def navigation(trip):
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute",key="nav"):
        with st.container(width="content"):
            st.title("TripShift AI",anchor=False)
        with st.container(horizontal=True, width="content", gap="xxsmall", key="links"):
            for i, label in enumerate(PAGES):
                navigate(label,label,f"nav{i}",S.page == label)
        st.button("New Trip",icon=":material/add:",key="new",on_click=start,args=(trip,))


def samples(trip):
    from src.sample_trips import sample
    with st.container(key="sampleGrid"):
        for col, city, region, title in zip(st.columns(2), ("Vancouver","Miami"),
                                           ("Canada","Florida"), ("Winter Escape","Tropical Getaway")):
            with col, st.container(key="city"+city):
                st.html(f'<div class="place">{icon("pin",16)} {city}, {region}</div><div class="cityname">{title}</div><div class="citymeta">5 days · Family adventure</div>')
                if st.button("Explore "+city+" →",key="sample"+city):
                    _, profile, days = sample(city)
                    begin(trip, profile, days)


def landing(trip):
    if S.page=="Home":
        with st.container(key="hero"):
            st.html('<div class="hero-title" role="heading" aria-level="2">Plans change.<br>Adventures continue.</div><div class="hero-sub">Weather-aware travel planning, personalized for you.</div>')
            with st.container(horizontal=True,gap="small"):
                navigate("Plan my trip","Plan","planHero",True)
                navigate("Try a sample trip","Samples","sampleHero")
    else:
        heading = "Choose your adventure" if S.page=="Samples" else "Start with a trip"
        st.html(f'<div class="pageTitle">{heading}</div><div class="sub">Choose a five-day trip with simulated weather, or make your own.</div>')
        navigate("Plan my trip","Plan","createFirst",True)
    section("Explore a sample trip")
    samples(trip)
    if S.page=="Home":
        section("How it works")
        steps = [("plan","Plan","Tell us about your trip."),("adapt","Adapt","See how changing conditions affect your plans."),
                 ("explore","Explore","Discover alternatives backed by trusted sources.")]
        st.html('<div class="steps">'+''.join(f'<div><div class="step-icon">{icon(key,23)}</div><b>0{i} — {name}</b><div class="small">{desc}</div></div>'
                    for i,(key,name,desc) in enumerate(steps,1))+'</div>')


@st.dialog("Sources & limitations")
def info():
    st.markdown("TripShift uses reviewed attraction and tourism pages. Check the official links before traveling. Prices can change, and hours, accessibility, safety and availability are never guaranteed.")
    st.markdown("Simulations are hypothetical. City forecasts come from [Open-Meteo](https://open-meteo.com/). Trip readiness counts resolved stops. No bookings are made.")
    st.markdown((ROOT/"docs/photography.md").read_text("utf-8"))


def footer():
    with st.container(key="footer",horizontal=True,vertical_alignment="center",horizontal_alignment="distribute"):
        with st.container(width="content",gap=None):
            st.html("<b>TripShift AI</b>")
            st.write("Your plans change. Your vacation doesn't have to.")
        if st.button("Sources & limitations", key="about"):
            info()
