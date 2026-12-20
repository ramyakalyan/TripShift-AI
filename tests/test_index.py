import json
import unittest
from uuid import uuid4

import chromadb
from chromadb.config import Settings
from langchain_core.documents import Document

from src.chunking import PROCESSED, TravelSplitter, chunk_pages, load_pages
from src.vector_store import sync


class FixtureModel:
    """Small deterministic test double for edge cases, never used by the index."""
    limit = 256

    def count(self, text):
        return len(text.split()) + 2

    def embed(self, texts):
        return [[1.0] + [0.0]*383 for _ in texts]


class IndexTests(unittest.TestCase):
    def test_heading_and_admission(self):
        group = "Age restrictions: condition\nAdult price (CAD): terms\nChild price (CAD): terms"
        heading = "# Example\n## Visit"
        text = heading + "\n" + ("word " * 171) + "\n" + ("tail " * 18) + "\n" + group
        parts = list(TravelSplitter(FixtureModel()).parts(text))
        self.assertEqual(len(parts), 2)
        self.assertIn(group, parts[-1][0])
        self.assertTrue(all(t.startswith(heading) for t, _ in parts))
        self.assertEqual(parts[1][1], 18)
        with self.assertRaises(ValueError):
            list(TravelSplitter(FixtureModel()).parts(heading + "\nAdult price: " + "word " * 260))

    def test_snapshot_integrity(self):
        # Every current source fits in one chunk. Revisit if a longer page is added.
        if not (PROCESSED / "chunks.json").exists():
            self.skipTest("Run the local index build first")
        pages = load_pages()
        chunks = json.loads((PROCESSED / "chunks.json").read_text("utf-8"))
        self.assertEqual([p.page_content for p in pages], [c["text"] for c in chunks])
        self.assertEqual(len(chunks), len({c["id"] for c in chunks}))
        self.assertTrue(all(c["metadata"]["token_count"] <= 256 for c in chunks))

    def test_incremental(self):
        client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
        collection = client.create_collection("fixture-" + uuid4().hex, embedding_function=None)
        self.addCleanup(client.delete_collection, collection.name)
        model = FixtureModel()
        pages = [Document(id=k, page_content=k, metadata={"document_id": k}) for k in "abc"]
        def run(group, rebuild=False):
            return sync(collection, chunk_pages(group, model), model, rebuild)
        self.assertEqual(run(pages[:2])["embedded"], 2)
        self.assertEqual(run(pages[:2])["embedded"], 0)
        pages[1].page_content = "new text"
        change = run(pages[1:])
        self.assertEqual((change["embedded"], change["removed"]), (2, 1))
        pages[1].metadata["name"] = "edited"
        change = run(pages[1:])
        self.assertEqual((change["metadata_only"], change["embedded"]), (1, 0))
        self.assertEqual(run(pages[1:], True)["embedded"], 2)
