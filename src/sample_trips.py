"""Example plans, not bookings or predictions. Day numbers start at one."""
from src.itinerary import paste
from src.traveler_profile import TravelerProfile
from src.weather import simulate

SAMPLES = {
    "Vancouver": ("Winter Escape to Vancouver", "2027-01-11", "2027-01-15", "CAD",
                  ("nature", "science", "art", "history"), (2, 3, 4), """
1 morning Stanley Park
2 morning Kitsilano Beach
2 afternoon English Bay Beach
3 morning Queen Elizabeth Park
3 afternoon Science World
4 morning Granville Island Public Market
4 afternoon Bloedel Conservatory
5 afternoon VanDusen Botanical Garden
"""),
    "Miami": ("Rainy Christmas in Miami", "2026-12-22", "2026-12-26", "USD",
             ("beach", "science", "children", "history"), (2, 3, 5), """
1 morning Miami Beach Botanical Garden
1 afternoon Phillip and Patricia Frost Museum of Science
2 morning Crandon Park
2 afternoon Amelia Earhart Park
3 morning Zoo Miami
3 afternoon Vizcaya Museum and Gardens
4 afternoon Haulover Park
5 morning Pérez Art Museum Miami
5 afternoon Wynwood Walls
"""),
}


def sample(city):
    title, start, end, currency, interests, wet, plan = SAMPLES[city]
    profile = TravelerProfile(destination=city, start=start, end=end, currency=currency,
                              adults=2, ages=(6, 6), budget=500, interests=interests, original=paste(plan))
    return title, profile, simulate(profile, overrides={d: "heavy rain" for d in wet})
