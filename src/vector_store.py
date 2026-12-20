"""Local cosine collection. Chroma never calls an embedding service."""
import chromadb
import numpy as np
from chromadb.config import Settings

from src.chunking import DATA
from src.embeddings import SIGNATURE

NAME = "tripshift_travel"


def open_collection(path=DATA / "chroma"):
    client = chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))
    return client.get_or_create_collection(
        NAME, configuration={"hnsw": {"space": "cosine"}}, embedding_function=None)


def sync(collection, chunks, model, rebuild=False):
    wanted = {c.id: c for c in chunks}
    if len(wanted) != len(chunks) or not wanted:
        raise ValueError("Empty index or duplicate IDs")
    old = collection.get(include=["metadatas"])
    previous = dict(zip(old["ids"], old["metadatas"]))
    metadata = {c.id: dict(c.metadata, embedding_model=SIGNATURE) for c in chunks}
    changed, refresh = [], []
    for cid, meta in metadata.items():
        prior = previous.get(cid) or {}
        if (rebuild or prior.get("content_hash") != meta["content_hash"]
                or prior.get("embedding_model") != SIGNATURE):
            changed.append(cid)
        elif prior != meta:
            refresh.append(cid)
    for start in range(0, len(changed), 64):
        ids = changed[start:start + 64]
        texts = [wanted[i].page_content for i in ids]
        vectors = np.asarray(model.embed(texts), dtype=np.float32)
        if vectors.shape != (len(ids), 384) or not np.isfinite(vectors).all():
            raise ValueError("Unexpected vector shape or invalid values")
        collection.upsert(ids=ids, documents=texts, embeddings=vectors,
                          metadatas=[metadata[i] for i in ids])
    if refresh:
        collection.update(ids=refresh, metadatas=[metadata[i] for i in refresh])
    stale = sorted(previous.keys() - wanted.keys())
    if stale:
        collection.delete(ids=stale)

    saved = collection.get(include=["embeddings", "documents", "metadatas"])
    matrix = np.asarray(saved["embeddings"])
    if (set(saved["ids"]) != wanted.keys() or matrix.shape != (len(wanted), 384)
            or not np.isfinite(matrix).all() or not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-4)):
        raise ValueError("Stored IDs or vectors failed verification")
    for cid, text, meta in zip(saved["ids"], saved["documents"], saved["metadatas"]):
        if text != wanted[cid].page_content or meta != metadata[cid]:
            raise ValueError(f"Chroma round-trip mismatch: {cid}")
    return dict(embedded=len(changed), metadata_only=len(refresh), removed=len(stale),
                unchanged=len(wanted)-len(changed)-len(refresh),
                vectors=collection.count(), dimensions=matrix.shape[1])


def search(collection, model, query):
    result = collection.query(query_embeddings=model.embed([query]), n_results=3,
                              include=["documents", "distances", "metadatas"])
    return [dict(chunk_id=cid, name=meta["name"], text=text, source_url=meta["source_url"],
                 cosine_similarity=round(1 - distance, 6))
            for cid, meta, text, distance in zip(*(result[key][0] for key in
                ("ids", "metadatas", "documents", "distances")))]
