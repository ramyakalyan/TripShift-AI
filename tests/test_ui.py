"""Streamlit interaction tests. Generation and weather failures are simulated."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from src.graph import build_graph
from src.llm import Completion

APP = Path(__file__).resolve().parents[1]/"app.py"


class Views(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP),default_timeout=150)
        self.app.session_state["_test_raise"] = True
        self.app.run()
        self.check()

    def check(self):
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

    def press(self, key):
        self.app.button(key=key).click().run()
        self.check()

    @property
    def trip(self):
        return self.app.session_state["tripshift_session"]

    def test_rescue(self):
        self.press("sampleVancouver")
        self.assertEqual(self.trip.profile.destination, "Vancouver")
        self.press("rescueCTA")
        self.press("runRescue")
        self.assertEqual(self.trip.report["metrics"]["after"]["resolved"],7)
        self.assertIsNone(self.trip.report["costs"]["difference"])
        self.press("simclear")
        self.press("runRescue")
        self.assertTrue(all(d["scenario"]=="clear" for d in self.trip.days.values()))
        self.press("nav0")
        self.press("sampleMiami")
        self.assertEqual(self.trip.profile.destination,"Miami")
        self.assertTrue(all(t["currency"]=="USD" for t in self.trip.current))
        self.press("new")
        self.assertIsNone(self.trip.profile)
        self.assertFalse(self.app.session_state["thread"])

    def test_custom(self):
        self.press("planHero")
        self.app.radio[0].set_value("Paste a plan").run()
        self.app.text_area[0].set_value("1 morning Stanley Park\n2 evening Unknown stop").run()
        create = next(b for b in self.app.button if b.label=="Create my trip")
        def missing(p):
            return {d.isoformat():dict(mode="unavailable",scenario="unknown",reason="Try simulation.") for d in p.dates}
        with patch("src.ui.planner.forecast",side_effect=missing):
            create.click().run()
        self.check()
        self.assertEqual(self.trip.report["metrics"]["review"],2)
        self.assertTrue(any("Forecast unavailable" in c.value for c in self.app.caption))

    def test_chat_session_and_evidence(self):
        calls = []
        def mock(messages):
            calls.append(1)
            refs=json.loads(messages[1][1])["references"]
            cite=next(iter(refs))
            return Completion(json.dumps({"items":[dict(cite=cite,lines=[1],fit="visit")]}),"mock")
        self.press("sampleVancouver")
        self.press("nav3")
        with patch("src.graph.build_graph",side_effect=lambda backend: build_graph(backend,mock)):
            self.app.chat_input[0].set_value("Tell me about Vancouver Aquarium.").run()
            self.check()
            self.assertTrue(self.app.session_state["last_graph"]["response"]["citations"])
            self.press("nav4")
            self.press("nav3")
            self.app.chat_input[0].set_value("Which of these attractions are free?").run()
            self.check()
            self.assertEqual(len(self.app.session_state["thread"]),2)
            self.assertEqual(len(calls),1)
