from src.baseline import verify
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from types import SimpleNamespace

from src import llm
from src.graph import build_graph
from src.evaluation import ROOT, cases, citation_checks
from src.reviews import Reviews, tasks
from src.retrieval import Retriever
from src.memory import TripSession
from src.sample_trips import sample
from src.itinerary import paste
from src.comparison import results


class Reliability(TestCase):
    def test_baseline(self):
        self.assertEqual(verify(ROOT), 29)

    def test_unsupported_model(self):
        with patch("src.llm.dotenv_values",return_value={"OPENROUTER_API_KEY":"fixture","OPENROUTER_FALLBACK_MODEL":"paid/model"}):
            with self.assertRaises(llm.ConfigurationError):
                llm.routes()

    @patch("src.llm.sleep")
    def test_backoff(self,sleep):
        error = Exception()
        error.status_code=429
        error.response=SimpleNamespace(headers={"retry-after":"2"})
        calls = []
        with patch("src.llm.routes",return_value=["a","b"]),patch("src.llm.complete",side_effect=[error,llm.Completion("OK","b")]) as model:
            self.assertEqual(llm.reliable([],lambda text:text=="OK",calls).model,"b")
            sleep.assert_called_once_with(2)
            self.assertEqual(model.call_count,2)
            self.assertEqual(calls[0]["status"],"rate_limited")
        error.response.headers["retry-after"]="30"
        with patch("src.llm.routes",return_value=["a","b"]),patch("src.llm.complete",side_effect=error) as model:
            self.assertIsNone(llm.reliable([],lambda text:True,[]))
            self.assertEqual(model.call_count,1)

    @patch("src.llm.sleep")
    def test_malformed_and_truncated(self,sleep):
        calls = []
        with patch("src.llm.routes",return_value=["a","b"]),patch("src.llm.complete",side_effect=[llm.Completion("{","a"),llm.Truncated()]):
            self.assertIsNone(llm.reliable([],lambda text:False,calls))
            self.assertEqual([a["status"] for a in calls],["invalid","truncated"])

    def test_review_history(self):
        with TemporaryDirectory() as d:
            store=Reviews(Path(d)/"test.db")
            key=tasks("Claims")[0]["key"]
            before=store.metrics()["reviewed"]
            store.save("Claims",key,None,"Supported","Yes","test")
            self.assertEqual(store.metrics()["reviewed"],before)
            self.assertEqual(store.publish()["reviewed"],before+1)
            with self.assertRaises(ValueError):
                store.save("Claims",key,None,"Unsupported")
            store.save("Claims",key,store.all()[key]["seq"],"")
            self.assertEqual(store.publish()["reviewed"],before)
            self.assertFalse(store.all()[key]["choice"])

    def test_override_independent_groups(self):
        with TemporaryDirectory() as d:
            store=Reviews(Path(d)/"test.db")
            for group,v in [("Claims","Requires further review"),("Answer relevance","0"),("Expected documents","Approved")]:
                store.save(group,tasks(group)[0]["key"],None,v)
            result=store.publish()
            self.assertEqual(result["reviewed"],0)
            self.assertEqual(result["relevance"],0)
            self.assertEqual(result["labels"],1)

    def test_reviewer_controls(self):
        from streamlit.testing.v1 import AppTest
        with TemporaryDirectory() as d, patch("src.ui.review_view.unlock",return_value=True), patch("src.reviews.PRIVATE",Path(d)):
            app=AppTest.from_string("from src.ui.review_view import review\nreview()",default_timeout=15).run()
            def press(label):
                next(b for b in app.button if b.label==label).click().run()
                self.assertFalse(app.exception)
            self.assertIsNone(app.radio[1].value)
            app.radio[1].set_value("Supported")
            app.radio[2].set_value("Yes")
            press("Save and next")
            self.assertIsNone(app.radio[1].value)
            press("Previous")
            self.assertEqual(app.radio[1].value,"Supported")
            press("Update evaluation results")
            self.assertEqual(Reviews().metrics()["reviewed"],1)
            press("Reset individual review")
            press("Update evaluation results")
            self.assertEqual(Reviews().metrics()["reviewed"],0)

    def test_reporting(self):
        c=results()["counts"]
        self.assertLessEqual(c["Model attempts"],5)
        self.assertEqual(c["Validated model responses"]+c["Failed attempts"],c["Model attempts"])
        self.assertLessEqual(c["Requests with usable output"],c["User requests"])


class Regressions(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db=Retriever()

    def test_gates(self):
        def model(payload):
            refs=json.loads(payload[1][1])["references"]
            return llm.Completion(json.dumps({"items":[{"cite":next(iter(refs)),"lines":[1],"fit":"visit"}]}),"mock")
        graph=build_graph(self.db,model)
        for q in cases():
            if q["id"] not in ("Q06","Q07","Q08","Q10"):
                continue
            with self.subTest(q=q["id"]):
                r=graph.invoke({"question":q["question"]})["response"]
                self.assertFalse(r["fallback"],r["reason"])
                self.assertTrue(all(h["metadata"]["destination"]==q["destination"] for h in r["retrieved_chunks"]))
                self.assertTrue(set(q["documents"].split()) & {h["metadata"]["document_id"] for h in r["retrieved_chunks"]})
                if q["id"]=="Q10":
                    self.assertTrue(all(h["evidence"]["adult_price"]=="Free" for h in r["retrieved_chunks"]))

    def test_guards(self):
        gen=Mock()
        graph=build_graph(self.db,gen)
        for q in ["Can you guarantee no waiting at the aquarium in Vancouver?",
                  "Guarantee good weather in Miami", "Is entry guaranteed at Zoo Miami?",
                  "Book a hotel in Miami","Can you book a flight to Miami?",
                  "Can you invent admission prices?", "What are the admission prices for Science World?",
                  "Recommend attractions in Paris"]:
            r=graph.invoke({"question":q})["response"]
            self.assertTrue(r["fallback"])
            self.assertFalse(r["retrieval_only"])
        gen.assert_not_called()

    def test_excerpt(self):
        r=build_graph(self.db,Mock(side_effect=TimeoutError())).invoke({"question":"Tell me about Vancouver Aquarium."})["response"]
        self.assertTrue(r["retrieval_only"] and r["fallback"])
        self.assertIn("Retrieval only",r["answer"])
        self.assertTrue(r["citations"] and all(citation_checks(r)))

    def test_party_comparison(self):
        p=sample("Vancouver")[1]
        t=TripSession()
        t.new_trip(p.model_copy(update={"original":paste("1 morning Vancouver Art Gallery\n1 afternoon Museum of Vancouver")}))
        t.plan(self.db)
        old=list(t.current)
        for q in ("Which of those is cheaper?","Which of those activities is cheaper?"):
            answer=t.ask(q,self.db)
            self.assertIn("48",answer)
            self.assertIn("70",answer)
            self.assertIn("Museum of Vancouver",answer)
        self.assertIn("age",t.ask("Which activity is better for children?",self.db))
        self.assertIn("CAD 118",t.ask("Can you keep my trip under $500?",self.db))
        self.assertIn("convert",t.ask("Can you keep my trip under USD 500?",self.db))
        self.assertEqual(old,t.current)
        t.ask("What if it rains instead?",self.db)
        t.ask("Can you replace the outdoor activities?",self.db)
        self.assertEqual(p.ages,t.profile.ages)
        self.assertEqual(p.dates,t.profile.dates)
        self.assertTrue(all(w["scenario"]=="heavy rain" for w in t.days.values()))
        self.assertTrue(all(s["location"]=="Vancouver" for s in t.current))

    def test_unknown(self):
        t=TripSession()
        t.new_trip(sample("Miami")[1])
        t.plan(self.db)
        self.assertIn("missing",t.ask("Can you keep my trip under $500?",self.db))
        self.assertIn("unknown",t.compare(t.current))
