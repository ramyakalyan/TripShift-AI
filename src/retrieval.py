"""Read-only retrieval over the existing Phase 3 snapshot."""
import csv
import json
from time import perf_counter

import chromadb
from chromadb.config import Settings
from rank_bm25 import BM25Okapi

from src.chunking import DATA, PROCESSED
from src.embeddings import LocalModel, SIGNATURE
from src.hybrid_search import fuse, select
from src.metadata_filters import Filters, eligible, fallback, interpret, normalize, tokens
from src.vector_store import NAME


class Retriever:
    def __init__(self, model=None):
        self.chunks = {c["id"]: c for c in json.loads((PROCESSED / "chunks.json").read_text("utf-8"))}
        with (PROCESSED / "activities.csv").open(encoding="utf-8-sig", newline="") as f:
            self.activities = {r["activity_id"]: r for r in csv.DictReader(f)}
        self.names = {a["name"]: a["destination"] for a in self.activities.values()}
        path = DATA / "chroma"
        if not (path / "chroma.sqlite3").is_file():
            raise RuntimeError("Missing Phase 3 index")
        client = chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))
        self.collection = client.get_collection(NAME, embedding_function=None)
        saved = self.collection.get(include=["metadatas","documents"])
        if set(saved["ids"]) != self.chunks.keys():
            raise RuntimeError("Index and chunk IDs differ")
        for cid, meta, text in zip(saved["ids"], saved["metadatas"], saved["documents"]):
            chunk = self.chunks[cid]
            if meta != dict(chunk["metadata"], embedding_model=SIGNATURE) or text != chunk["text"]:
                raise RuntimeError(f"Stale index entry: {cid}")
        self.model = model or LocalModel()
        self.ids = list(self.chunks)
        self.bm25 = BM25Okapi([self.keywords(self.chunks[i]) for i in self.ids])

    @staticmethod
    def keywords(chunk):
        m = chunk["metadata"]
        return tokens(chunk["text"]) + [m["setting"], m["category"], normalize(m["name"]).replace(" ", "_")]

    def hit(self, cid, method, score, rank):
        c = self.chunks[cid]
        return dict(chunk_id=cid, text=c["text"], metadata=c["metadata"],
                    **{method+"_rank": rank, method+"_score": float(score)})

    def semantic(self, query, allowed):
        if not allowed:
            return []
        result = self.collection.query(query_embeddings=self.model.embed([query]),
                                       ids=sorted(allowed), n_results=min(10, len(allowed)),
                                       include=["distances"])
        return [self.hit(cid, "semantic", 1-distance, i)
                for i, (cid, distance) in enumerate(zip(result["ids"][0], result["distances"][0]), 1)]

    def keyword(self, query, name, allowed):
        terms = tokens(query)
        if name:
            terms.append(normalize(name).replace(" ", "_"))
        scores = self.bm25.get_scores(list(dict.fromkeys(terms)))
        hits = [(cid, s) for cid, s in zip(self.ids, scores) if cid in allowed and s > 0]
        hits.sort(key=lambda pair: (-pair[1], pair[0]))
        return [self.hit(cid, "bm25", score, i) for i, (cid, score) in enumerate(hits[:10], 1)]

    def search(self, query, filters=None, top_k=5, rrf_constant=60):
        start = perf_counter()
        intent, issue = interpret(query, filters or Filters(), self.names)
        if not issue and self.model.count(query) > self.model.limit:
            issue = fallback("query_too_long", "Shorten the query to fit the local encoder.")
        if issue:
            return {**issue, "results": [], "semantic": [], "bm25": [], "fused": [],
                    "timing_ms": dict(semantic=None, bm25=None, hybrid=(perf_counter()-start)*1000)}
        allowed = {cid for cid, c in self.chunks.items() if eligible(
            c["metadata"], self.activities[c["metadata"]["activity_id"]], intent)}
        ready = perf_counter()
        semantic = self.semantic(query, allowed)
        middle = perf_counter()
        bm25 = self.keyword(query, intent["name"], allowed)
        end = perf_counter()
        fused = fuse(semantic, bm25, rrf_constant)
        results, issue = select(fused, intent, self.activities, top_k)
        response = issue or {"status": "ok", "reason": "", "missing": ""}
        notes = []
        if intent["weather"]:
            notes.append("Weather fit is inferred. Current conditions, closures and seasonal availability are unverified.")
        if intent["family"]:
            notes.append("Family amenities and child pricing do not confirm suitability for a specific age.")
        if intent["price"]:
            notes.append("Check age bands, residency, taxes and date conditions before quoting a price.")
        if intent["budget"] is not None:
            notes.append("Only adult base admission is compared. Variable or unknown prices remain unconfirmed.")
        return dict(**response, results=results, semantic=semantic, bm25=bm25, fused=fused,
                    notes=notes, timing_ms=dict(semantic=(middle-ready)*1000, bm25=(end-middle)*1000,
                                                hybrid=(perf_counter()-start)*1000))
