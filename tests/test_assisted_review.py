from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from src.review_guide import catalog, guide, html_report
from src.reviews import tasks, OPTIONS, Reviews


class SuggestedReview(TestCase):
    def test_guide_is_complete_and_bound_to_tasks(self):
        data=catalog()
        all_keys=set()
        self.assertEqual(len(data[3]),34)
        for g in OPTIONS:
            for row in tasks(g):
                all_keys.add(row["key"])
                item=guide(g,row,data)
                s=item["suggestion"]
                self.assertIn(s["rating"],OPTIONS[g])
                self.assertTrue(s["reason"] and s["confidence"])
                self.assertTrue(item["refs"] or item["rule"])
                self.assertTrue(all(k in data[0] for k in item["refs"]+item["extra"]))
                if g!="Expected documents":
                    self.assertEqual(item["actual"],row["answer"])
                self.assertIsNone(guide(g,dict(row,key="different"),data)["suggestion"])
        self.assertEqual(all_keys,set(data[3]))
        self.assertEqual(html_report(data).count("<article "),34)

    def test_confirm_then_override(self):
        with TemporaryDirectory() as temp, patch("src.ui.review_view.unlock",return_value=True), \
                patch("src.reviews.PRIVATE",Path(temp)), patch("src.llm.complete",side_effect=AssertionError):
            app=AppTest.from_string("from src.ui.review_view import review\nreview()",default_timeout=20).run()
            def press(title):
                next(b for b in app.button if b.label==title).click().run()
                self.assertFalse(app.exception)
            self.assertFalse(Reviews().all())
            self.assertIsNone(app.radio[1].value)
            self.assertIsNone(app.radio[2].value)
            press("Approve suggestion and next")
            store=Reviews()
            self.assertEqual(len(store.all()),1)
            self.assertEqual(store.metrics()["reviewed"],0)
            self.assertEqual(app.selectbox[0].value,1)
            app.radio[1].set_value("Unsupported")
            app.radio[2].set_value("No")
            press("Approve suggestion and next")
            self.assertEqual(len(store.all()),1)
            press("Save and next")
            press("Update evaluation results")
            self.assertEqual(store.metrics()["faithfulness"],.5)
            app.radio[0].set_value("Expected documents").run()
            press("Next flagged")
            self.assertEqual(app.selectbox[0].value,4)
            press("Approve suggestion and next")
            self.assertEqual(store.all()[tasks("Expected documents")[4]["key"]]["choice"],"Requires further review")
            app.radio[0].set_value("Answer relevance").run()
            press("Approve suggestion and next")
            press("Update evaluation results")
            self.assertEqual(store.metrics()["relevance"],2)
            self.assertEqual(store.metrics()["labels"],0)
