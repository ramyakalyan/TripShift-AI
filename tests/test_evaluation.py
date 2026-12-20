import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

from src.evaluation import cases, citation_checks, load, read, score, summary, timing
from src.evaluation_report import quality, total, status, targets


class Metrics(unittest.TestCase):
    def test_same_document_and_short_list(self):
        self.assertEqual(score(["a","a","b"],["b","c"],True),
                         dict(precision=.2,recall=.5,hit=1,mrr=.5))

    def test_no_relevant(self):
        self.assertEqual(score(["x"],[]),{})
        self.assertEqual(score([],["a"],True)["mrr"],0)
        self.assertEqual(score(["x"]*5+["a"],["a"])["mrr"],.5)
        self.assertEqual(score(list("abcdef"),["f"])["hit"],0)

    def test_missing_and_empty(self):
        self.assertIsNone(timing([])["average"])
        self.assertIsNone(summary([])["hit"])
        self.assertIsNone(total([{"n":1},{}],"n"))
        self.assertIsNone(score(["x"],["x"])["recall"])
        self.assertEqual(timing([None,0,1,4])["p95"],4)
        self.assertIsNone(quality([],[])["faithfulness"])

    def test_pending_reviews(self):
        r = quality([dict(final_status=s,citation_support=a) for s,a in
                    [("Supported","Yes"),("Contradicted","No"),("Requires manual review","")]],[])
        self.assertEqual(r["reviewed"],2)
        self.assertEqual(r["faithfulness"],.5)
        self.assertIsNone(r["coverage"])
        self.assertEqual(status(("Faithfulness","", "",1,2,1,.95,"")),"Pending")

    def test_links(self):
        meta = dict(document_id="A",chunk_id="a",source_url="https://example.org")
        r = dict(retrieved_chunks=[dict(metadata=meta)],citations=[dict(meta,id="[1]")],
                 answer="[1](https://example.org) [2](https://example.org) [1](https://invalid.example)")
        self.assertEqual(citation_checks(r),[True,False,False])
        r["citations"][0]["document_id"]="B"
        self.assertFalse(any(citation_checks(r)))

    def test_load_and_scope(self):
        questions = cases()
        self.assertGreaterEqual(len(questions),20)
        self.assertGreaterEqual(sum(q["split"]=="held-out" for q in questions),5)
        ids = {q["id"] for q in questions if not q["fallback"] and not q["prior_context"]}
        rows = read("retrieval_results.csv")
        self.assertEqual(len(rows),len(ids)*3)
        self.assertEqual({r["id"] for r in rows},ids)
        self.assertEqual(len(targets(load("performance_metrics.json"))),5)
        self.assertTrue(all(r["split"]=="development" for r in read("before_after_comparison.csv")))

    def test_reports_and_downloads(self):
        from src.evaluation import OUT
        m = load("performance_metrics.json")
        self.assertEqual(m["claims"],len(read("claim_review.csv")))
        self.assertLessEqual(m["reviewed"],m["claims"])
        self.assertEqual(m["live"],sum(r["kind"]=="Live" for r in read("generation_results.csv")))
        self.assertIn("TripShift AI",(OUT/"evaluation_report.html").read_text("utf-8"))
        for file in ("claim_review.csv","retrieval_results.csv","generation_results.csv","evaluation_report.html"):
            text = (OUT/file).read_text("utf-8")
            self.assertNotIn("Bearer ",text)
            self.assertNotIn("sk-or-",text)

    def test_dashboard(self):
        app = AppTest.from_string("from src.ui.evaluation_view import dashboard\ndashboard()",default_timeout=25)
        with patch("src.llm.complete",side_effect=AssertionError):
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.get("download_button")),4)
            app.selectbox[0].select("Unsupported questions").run()
            self.assertFalse(app.exception)
            app.selectbox[1].select("Hybrid").run()
            self.assertIn("No cases",app.info[0].value)
            app.selectbox[0].select("All").run()
            app.text_input[0].input("Q25").run()
            self.assertEqual(len(app.selectbox[2].options),1)
            self.assertFalse(app.exception)

    def test_partial_dashboard(self):
        with patch("src.ui.evaluation_view.load",return_value={}):
            app = AppTest.from_string("from src.ui.evaluation_view import dashboard\ndashboard()").run()
            self.assertFalse(app.exception)
            self.assertIn("incomplete",app.info[0].value)
