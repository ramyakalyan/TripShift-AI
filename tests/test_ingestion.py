import csv
import json
import unittest

from src.ingestion import OUT, RAW, ROOT, build, clean, summary


class IngestionTest(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(RAW.read_text(encoding="utf-8-sig"))

    def test_clean(self):
        html = """<nav>Home</nav><h2>Visit</h2><div class="ad">Buy</div>
                  <script>bad()</script><p>Hours &amp;  access</p>"""
        self.assertEqual(clean(html), "Visit Hours & access")

    def test_invalid_source(self):
        self.raw["pages"][0]["source_url"] = "https://example.com/fake"
        with self.assertRaises(ValueError):
            build(self.raw)

    def test_duplicate(self):
        self.raw["pages"].append(self.raw["pages"][0])
        with self.assertRaises(ValueError):
            build(self.raw)

    def test_published_files(self):
        rows, docs, manifest = build(self.raw)
        for name, expected in [("activities", rows), ("source_manifest", manifest)]:
            with (OUT / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual(list(csv.DictReader(f)), [
                    {k: record.get(k, "") for k in expected[0]} for record in expected])
        self.assertEqual(json.loads((OUT / "travel_documents.json").read_text("utf-8")), docs)
        self.assertEqual((ROOT / "docs/corpus_summary.md").read_text("utf-8"),
                         summary(rows, docs, manifest))
        self.assertEqual({r["destination"] for r in rows}, {"Miami", "Vancouver"})
        for d in docs:
            self.assertNotIn(d["weather_suitability"], d["text"])
            self.assertEqual(sum(d["document_id"] in r["document_id"].split(" | ")
                                 for r in rows), 1)
