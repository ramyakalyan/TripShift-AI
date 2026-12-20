import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class LandingPageTest(unittest.TestCase):
    def test_title_and_tagline(self):
        path = Path(__file__).resolve().parents[1] / "app.py"
        page = AppTest.from_file(str(path)).run(timeout=20)
        self.assertFalse(page.exception)
        self.assertEqual(page.title[0].value, "TripShift AI")
        self.assertEqual(
            page.markdown[0].value,
            "Your plans change. Your vacation doesn't have to.",
        )
