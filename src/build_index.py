"""Run from the repository root with python -m src.build_index."""
import argparse
import json
import time

from src.chunking import KEYS, PROCESSED, chunk_pages, load_pages

QUERIES = [
    "Indoor activities for children during heavy rain in Vancouver.",
    "Educational science activities for families in Miami.",
    "Places to see marine animals.",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="Re-embed all current chunks")
    parser.add_argument("--search", action="store_true", help="Run the three unfiltered demo queries")
    args = parser.parse_args()
    start = time.perf_counter()
    from src.embeddings import LocalModel
    from src.vector_store import open_collection, search, sync

    pages = load_pages()
    model = LocalModel()
    chunks = chunk_pages(pages, model)
    sizes = [c.metadata["token_count"] for c in chunks]
    overlaps = [c.metadata["overlap_tokens"] for c in chunks]
    # A failed validation raises before we publish a new chunks file.
    stats = dict(documents=len(pages), chunks=len(chunks), model_limit=model.limit,
                 avg_tokens=round(sum(sizes)/len(sizes), 2), min_tokens=min(sizes),
                 max_tokens=max(sizes), actual_overlaps=sorted(set(overlaps)),
                 missing_metadata=sum(not c.metadata.get(k) for c in chunks for k in (*KEYS, "chunk_id")),
                 duplicate_ids=len(chunks)-len({c.id for c in chunks}),
                 failed_documents=len({p.id for p in pages}-{c.metadata["document_id"] for c in chunks}),
                 over_limit_documents=len({c.metadata["document_id"] for c in chunks
                                           if c.metadata["token_count"] > model.limit}))
    collection = open_collection()
    stats.update(sync(collection, chunks, model, args.rebuild))
    output = PROCESSED / "chunks.json"
    data = [dict(id=c.id, text=c.page_content, metadata=c.metadata) for c in chunks]
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if not output.exists() or output.read_text("utf-8") != payload:
        temp = output.with_suffix(".tmp")
        temp.write_text(payload, encoding="utf-8")
        temp.replace(output)
    stats["seconds"] = round(time.perf_counter()-start, 3)
    print(json.dumps(stats), flush=True)
    if args.search:
        results = {q: search(collection, model, q) for q in QUERIES}
        print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
