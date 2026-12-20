import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo
from datetime import datetime
import requests

from src.budget import admission
from src.disruption import rescue, impact
from src.export import export_html
from src.graph import build_graph
from src.itinerary import Entry, paste, resolve
from src.llm import Completion
from src.memory import session
from src.retrieval import Retriever
from src.sample_trips import sample
from src.traveler_profile import TravelerProfile
from src.weather import simulate, forecast, _fetch


def profile(plan="1 morning Stanley Park", **changes):
    base = dict(destination="Vancouver", start="2027-01-11", end="2027-01-12",
                currency="CAD", original=paste(plan))
    return TravelerProfile(**{**base, **changes})


class RescueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Retriever()
        cls.samples = {}
        for city in ("Vancouver","Miami"):
            _, p, days = sample(city)
            cls.samples[city] = rescue(p, days, cls.engine)

    def test_vancouver_heavy(self):
        result = self.samples["Vancouver"]
        self.assertEqual({d["action"] for d in result["decisions"]}, {"KEEP","MOVE","REPLACE","REVIEW"})
        self.assertGreater(result["metrics"]["after"]["percent"], result["metrics"]["before"]["percent"])

    def test_miami_heavy(self):
        r = self.samples["Miami"]
        self.assertGreater(r["metrics"]["replaced"], 0)
        self.assertTrue(all(s["location"] == "Miami" for s in r["revised"]))
        self.assertTrue(all(d["action"] == "REVIEW" for d in r["decisions"] if d["original"]["day"] == 4))

    def test_clear(self):
        p = profile()
        self.assertEqual(rescue(p, simulate(p), self.engine)["metrics"]["retained"], 1)

    def test_weather(self):
        p = profile()
        s = resolve(p,p.original[0],self.engine.activities)
        for kind in ["snow", "extreme heat", "heavy rain", "cancellation"]:
            self.assertEqual(impact(s, simulate(p, kind))[0], "affected")
        self.assertEqual(impact(s, simulate(p, "light rain"))[0], "uncertain")

    def test_cancel_one(self):
        p = profile("1 morning Stanley Park\n1 afternoon English Bay Beach")
        r = rescue(p, simulate(p, overrides={1:("cancellation","morning")}), self.engine)
        self.assertEqual([d["action"] for d in r["decisions"]], ["MOVE","KEEP"])

    def test_unknown(self):
        p = profile("1 morning Unknown Site\n2 morning Science World")
        r = rescue(p, simulate(p), self.engine)
        self.assertEqual(r["metrics"]["review"], 1)
        self.assertIsNone(r["costs"]["difference"])
        self.assertIsNone(r["costs"]["original"]["remaining"])
        self.assertFalse(r["original"][0]["sources"])

    def test_weather_failure(self):
        d = datetime.now(ZoneInfo("America/Vancouver")).date()
        p = profile(start=d, end=d)
        _fetch.cache_clear()
        with patch("src.weather.requests.get", side_effect=requests.Timeout):
            days = forecast(p)
            self.assertEqual(days[d.isoformat()]["mode"], "unavailable")
            self.assertEqual(rescue(p,days,self.engine)["metrics"]["review"], 1)
        p = profile(start="2099-01-01", end="2099-01-02")
        self.assertIn("16-day",forecast(p)["2099-01-01"]["reason"])

    def test_cache(self):
        _fetch.cache_clear()
        self.addCleanup(_fetch.cache_clear)
        d = datetime.now(ZoneInfo("America/Vancouver")).date()
        p = profile(start=d,end=d)
        with patch("src.weather.requests.get") as get:
            get.return_value.json.return_value = {"timezone":"America/Vancouver",
                "daily":{"time":[d.isoformat()],"weather_code":[65]}}
            self.assertEqual(forecast(p)[d.isoformat()]["scenario"],"heavy rain")
            forecast(p)
            get.assert_called_once()

    def test_validation(self):
        for settings in (dict(destination="Paris"),dict(currency="USD"),dict(ages=(-1,))):
            with self.assertRaises(ValueError):
                profile(**settings)
        with self.assertRaises(ValueError):
            profile("1 morning Stanley Park\n1 morning Science World")

    def test_budget(self):
        p = profile("1 morning Museum of Vancouver", adults=2, ages=(6,6),budget=100)
        r = rescue(p,simulate(p),self.engine)
        self.assertEqual(r["costs"]["revised"]["remaining"],52)
        with self.assertRaises(ValueError):
            admission(p,self.engine.activities["MIA22"])
        p = profile("1 morning Zoo Miami",destination="Miami",currency="USD",adults=2,ages=(2,6,13))
        self.assertEqual(admission(p,self.engine.activities["MIA08"]),116)
        self.assertEqual(admission(p,self.engine.activities["MIA22"]),0)
        self.assertIsNone(admission(p,self.engine.activities["MIA06"]))

    def test_constrained_budget(self):
        p = profile(end="2027-01-11",budget=1)
        result = rescue(p,simulate(p,"heavy rain"),self.engine)
        self.assertTrue(all(s["price"] is None or s["price"]<=1 for s in result["revised"]))
        self.assertIsNone(result["costs"]["revised"]["remaining"])

    def test_no_duplicates_or_conflicts(self):
        for r in self.samples.values():
            slots = r["revised"]
            self.assertEqual(len(slots),len({s["id"] for s in slots}))
            self.assertEqual(len(slots),len({(s["date"],s["period"]) for s in slots}))

    def test_session(self):
        a, b = {}, {}
        first = session(a)
        first.new_trip(profile())
        self.assertIn("Simulated",first.ask("What if it rains?",self.engine))
        self.assertTrue(session(a).turns)
        self.assertIsNone(session(b).profile)
        first.reset_conversation()
        self.assertFalse(first.turns)
        self.assertTrue(first.profile)
        first.clear_preferences()
        self.assertIsNone(first.profile)
        self.assertFalse(first.current)

    def test_followups(self):
        s = session({})
        _, p, days = sample("Vancouver")
        s.new_trip(p, days)
        s.plan(self.engine)
        self.assertIn("free",s.ask("Which of these attractions are free?",self.engine))
        self.assertIn("age",s.ask("Which of these is better for six-year-olds?",self.engine))
        s.ask("Can you make it cheaper?",self.engine)
        s.ask("Can you replace the outdoor activities?",self.engine)
        s.new_trip(profile())
        s.plan(self.engine)
        self.assertIn("Moved",s.ask("Can we move that activity to another day?", self.engine))
        self.assertEqual(s.current[0]["day"],2)

    def test_graph_explains_verified_choice(self):
        p = profile(end="2027-01-11", adults=2, ages=(6,6))
        graph = build_graph(self.engine, lambda messages: Completion(
            '{"items":[{"cite":"[1]","lines":[1],"fit":"visit"}]}',"mock"))
        r = rescue(p, simulate(p, "snow"), self.engine, graph)
        d = r["decisions"][0]
        self.assertEqual(d["action"],"REPLACE")
        self.assertIn(d["revised"]["sources"][0], d["explanation"])

    def test_export(self):
        data = export_html("<test>", self.samples["Miami"]).decode()
        self.assertIn("&lt;test&gt;", data)
        self.assertIn("SIMULATION", data)
        self.assertIn('href="https://',data)

    def test_party_types(self):
        for adults in (1, 2, 5):
            p = profile("1 afternoon Museum of Vancouver", adults=adults, budget=500)
            report = rescue(p, simulate(p), self.engine)
            self.assertEqual(report["costs"]["revised"]["total"], adults*24)
            self.assertEqual(report["costs"]["difference"], 0)
        p = profile("1 afternoon Museum of Vancouver", budget=1)
        self.assertEqual(rescue(p, simulate(p), self.engine)["metrics"]["review"], 1)

    def test_access_and_unknown(self):
        p = profile("1 morning Stanley Park", accessibility=("wheelchair",))
        self.assertEqual(rescue(p, simulate(p), self.engine)["metrics"]["review"], 1)
        p = profile("1 evening <script>Unlisted</script>")
        self.assertNotIn("<script>", export_html("Test", rescue(p, simulate(p),self.engine)).decode())
