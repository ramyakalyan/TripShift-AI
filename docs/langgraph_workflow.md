# TripShift AI · LangGraph

Build the compiled graph once per application process to reuse the local model and
read-only vector index. Each invoke starts with a new question. There is no memory,
checkpointer, simulator or UI. The public output schema exposes only response.

```mermaid
flowchart TD
    START --> understand --> extract
    extract -->|supported| retrieve --> evaluate
    extract -->|blocked or unclear| finish
    evaluate -->|sufficient| generate
    evaluate -->|missing facts| finish
    generate -->|plan received| validate
    generate -->|configuration or API error| finish
    validate --> finish --> END
```

1. **Understand** checks empty questions, common injection requests, bookings and forecasts.
2. **Extract** uses the existing destination and preference interpreter. It can request a destination before generation.
3. **Retrieve** runs Phase 4 hybrid search. Only the query is embedded.
4. **Evaluate** checks the retrieval fallback, documents and applicable evidence for education, family preferences or opening hours.
5. **Generate** sends the question, preferences and numbered lines to a LangChain chat model. The model chooses a structured answer plan.
6. **Validate** checks IDs and facts, drops invalid items and assembles Markdown from trusted metadata. It withholds unverifiable responses.
7. **Finish** emits the same response shape on all paths. Fields include question, destination, preferences, answer, recommended_activities, recommendation_rationale, citations, retrieved_chunks, retrieval_method, retrieval_rankings, fallback, reason, retrieval_ms, generation_ms, total_ms, model, token_usage and cost_usd.

The raw draft and credentials are absent from the returned response. Each retrieved chunk
includes metadata and its Phase 4 scores. Fallback paths can have zero chunks. A zero
stage duration indicates a skipped stage or a value below timer precision. Null usage
or cost means unavailable. Total time covers workflow processing from the first node,
excluding graph construction and model initialization.

## Run

Run the offline tests in PowerShell from the project folder.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For one live question after configuring a new key, start Python with
` .\.venv\Scripts\python.exe ` and enter the following.

```python
from src.graph import build_graph
graph = build_graph()
result = graph.invoke({"question": "Recommend educational activities in Miami suitable for children."})["response"]
print(result["answer"])
print(result["fallback"], result["reason"], result["total_ms"])
```

A rejected request or missing evidence uses no model calls. A supported question can
make one request. Tests inject a fake generator, so the test suite needs no credentials.
