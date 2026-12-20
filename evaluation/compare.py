"""Run with python -m evaluation.compare. No writes to the vector collection."""
import csv
from pathlib import Path

from src.retrieval import Retriever
from src.hybrid_search import select, fuse
from src.metadata_filters import Filters, interpret

HERE = Path(__file__).resolve().parent


def main():
    engine = Retriever()
    with (HERE / "relevance.csv").open(encoding="utf-8-sig", newline="") as f:
        questions = list(csv.DictReader(f))
    rows = []
    for item in questions:
        result = engine.search(item["question"])
        intent, issue = interpret(item["question"], Filters(), engine.names)
        statuses = {}
        for method in ("semantic", "bm25"):
            if issue:
                statuses[method] = issue["reason"]
                continue
            hits = result[method]
            single = fuse(hits, []) if method == "semantic" else fuse([], hits)
            _, problem = select(single, intent, engine.activities, 5)
            statuses[method] = problem["reason"] if problem else "ok"
        final = {r["chunk_id"]: r["final_rank"] for r in result["results"]}
        summary = {"question_id": item["id"], "question": item["question"],
                   "semantic_status": statuses["semantic"], "bm25_status": statuses["bm25"],
                   "status": result["status"], "reason": result["reason"], "missing": result["missing"],
                   **{k+"_ms": round(v, 3) if v is not None else "" for k, v in result["timing_ms"].items()}}
        for row in result["fused"] or [{}]:
            m = row.get("metadata", {})
            rows.append(dict(**summary, document_id=m.get("document_id"), chunk_id=row.get("chunk_id"),
                             attraction=m.get("name"), source_url=m.get("source_url"),
                             **{k: row.get(k) for k in ("semantic_rank", "semantic_score", "bm25_rank",
                                                        "bm25_score", "rrf_rank", "rrf")},
                             final_rank=final.get(row.get("chunk_id")), text=row.get("text")))
        print(item["id"], result["reason"] or "ok", *(round(v, 3) if v is not None else "-" for v in result["timing_ms"].values()))
        for method in ("semantic", "bm25", "results"):
            print(method, " ".join(h["metadata"]["document_id"] for h in result[method]))
    with (HERE / "retrieval_comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
