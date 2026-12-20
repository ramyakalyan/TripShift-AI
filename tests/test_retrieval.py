import unittest
from unittest.mock import patch

from src.hybrid_search import fuse
from src.retrieval import Filters, Retriever


class RetrievalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Retriever()

    def test_destination_and_setting(self):
        r = self.engine.search("Indoor activities for children in Vancouver during heavy rain?")
        for method in ("semantic", "bm25", "results"):
            self.assertTrue(r[method])
            for hit in r[method]:
                self.assertEqual(hit["metadata"]["destination"], "Vancouver")
                self.assertNotEqual(hit["metadata"]["setting"], "outdoor")

    def test_exact_and_fusion(self):
        r = self.engine.search("Tell me about Vancouver Aquarium.")
        self.assertEqual(r["bm25"][0]["metadata"]["name"], "Vancouver Aquarium")
        self.assertEqual({h["metadata"]["name"] for h in r["results"]}, {"Vancouver Aquarium"})
        self.assertTrue(all(h["bm25_score"] > 0 for h in r["bm25"]))
        self.assertEqual(len(r["fused"]), len({h["chunk_id"] for h in r["fused"]}))
        hits = fuse([{"chunk_id": "a", "semantic_rank": 2}]*2,
                    [{"chunk_id": "a", "bm25_rank": 1}], 10)
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0]["rrf"], 1/12 + 1/11)

    def test_meaning(self):
        r = self.engine.search("Where can children see marine animals?")
        self.assertIn("TS026-000", [h["chunk_id"] for h in r["semantic"]])
        self.assertEqual(r["results"][0]["metadata"]["name"], "Vancouver Aquarium")

    def test_fallbacks(self):
        for q, reason in [
            ("What can I do in Paris tomorrow?", "unsupported_destination"),
            ("Can you recommend a hotel in Tokyo?", "unsupported_destination"),
            ("What can I do in Berlin?", "unsupported_destination"),
            ("How do I bake bread?", "unrelated"),
            ("Where can I go skiing in Miami?", "undocumented_activity"),
            ("What dinosaur activities are available in Vancouver?", "no_evidence"),
            ("What are the admission prices for Science World?", "pricing_unverified"),
        ]:
            with self.subTest(q=q):
                result = self.engine.search(q)
                self.assertEqual(result["reason"], reason)
                self.assertFalse(result["results"])
                self.assertTrue(result["missing"])

    def test_preferences_and_top_k(self):
        r = self.engine.search("Activities", Filters(destination="Miami", category="science",
                                                     family=True, weather="rain"), top_k=1)
        self.assertEqual(len(r["results"]), 1)
        self.assertEqual(r["results"][0]["metadata"]["category"], "science")
        self.assertEqual(r["results"][0]["evidence"]["family_evidence"], "unknown")

    def test_price_scope(self):
        bad = self.engine.search("Things to do in Miami", Filters(currency="CAD", budget=20))
        self.assertEqual(bad["reason"], "currency_mismatch")
        ok = self.engine.search("Activities", Filters(currency="USD", budget=20, setting="indoor"))
        self.assertTrue(ok["results"])
        for hit in ok["results"]:
            self.assertEqual(hit["metadata"]["currency"], "USD")
            self.assertEqual(hit["metadata"]["setting"], "indoor")
            self.assertEqual(hit["evidence"]["budget_status"], "within_base_price")

    def test_read_only(self):
        db = self.engine.collection
        before = db.get(include=["metadatas"])
        with patch.object(db, "upsert", side_effect=AssertionError), \
                patch.object(db, "delete", side_effect=AssertionError), \
                patch.object(db, "update", side_effect=AssertionError), \
                patch.object(db, "add", side_effect=AssertionError), \
                patch.object(self.engine.model, "embed", wraps=self.engine.model.embed) as embed:
            q = "Tell me about Vancouver Aquarium."
            for _ in range(2):
                self.engine.search(q)
            self.assertEqual([c.args[0] for c in embed.call_args_list], [[q], [q]])
        self.assertEqual(db.get(include=["metadatas"]), before)
