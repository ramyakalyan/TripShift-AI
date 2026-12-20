# Phase 4 · Finding evidence

Run the comparison from the project root in PowerShell with the existing Phase 3 index.

```powershell
.\.venv\Scripts\python.exe -m evaluation.compare
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Search from Python

```python
from src.retrieval import Filters, Retriever

engine = Retriever()  # keep this object for the session
answer = engine.search(
    "Indoor activities in Vancouver",
    Filters(destination="Vancouver", family=True, weather="rain"),
    top_k=5, rrf_constant=60,
)
print(answer["status"], answer["missing"])
for hit in answer["results"]:
    print(hit["final_rank"], hit["metadata"]["name"], hit["metadata"]["source_url"])
```

The engine opens the existing tripshift_travel collection and checks stored text, metadata,
model signature and IDs against chunks.json. It builds a small in-memory BM25 index once
per Retriever. It embeds only the question with the cached MiniLM model. No document
embedding, vector mutation, web scraping, generation or weather lookup occurs.

## Candidate lists and final ranking

1. Parse the request. Use destination names and the known venue list to find a city.
   Use a structured destination whenever possible. Unknown explicit destinations or
   conflicting cities stop both searches. Free-form place detection is heuristic.
2. Produce one shared list of eligible chunk IDs. Chroma searches those IDs by cosine
   similarity. BM25 scores the same chunks with corpus-wide word frequencies and selects
   eligible matches. Each list is capped at ten. BM25 keeps only positive scores.
   Normalize case, accents, possessives and selected plurals. City names are handled by
   the filter, and whole normalized attraction names including cities get a separate
   phrase token. BM25 includes category and setting alongside text.
3. Reciprocal rank fusion rewards high positions. For each chunk, add 1/(60 + rank)
   once for each list containing it, with ranks starting at one. A chunk ranked first
   in both earns 2/61. Missing ranks contribute zero. The constant is configurable.
   Chunk IDs break ties. All original ranks and scores are retained.
4. Apply evidence checks and preference ordering. Exact venue questions require that
   venue. Topic questions require supporting terms or categories. Marine requests
   require marine content or aquarium plus animal evidence. Specific residual terms
   require a lexical match. Broad discovery questions can rely on metadata.
5. Multiply RRF by 1 + 0.12 times the preference tier. Indoor requests or winter give
   indoor venues two points and mixed venues one. Dry or mild weather can add one
   outdoor/mixed point. Family amenities get two points, otherwise known child terms
   get one. Interactive content adds one for families. Selected administrative phrases
   reduce discovery priority by one. Preserve the raw RRF rank separately.
6. Greedily drop near copies with at least 0.8 Jaccard similarity between sets of
   normalized words. Different pages about the same attraction can have complementary
   information. Return up to top_k chunks, five by default. Never pad a shortlist.

## Constraints and insufficient evidence

Use Filters(category="science") or Filters(setting="indoor") for exact metadata
matches. Free-form indoor or adverse weather requests remove outdoor-only records,
but can include mixed sites. Weather fit is inferred from exposure. Neither storm
operation nor age-specific suitability is established. Family preference is soft,
so missing family data does not exclude a venue. Evidence lists supporting page IDs
and links from activities.csv. Consult those pages before citing a joined fact.

Filters(budget=25, currency="CAD") means one adult's base admission at most CAD 25.
A destination implies its local currency. Conflicts and ambiguous budgets stop the search.
There is no conversion. Check price qualifiers including taxes, group size and residency.
For numeric comparisons use free admission, plain prices, labelled general rates or
leading amounts with parenthetical conditions. Do not infer a guarantee from ranges,
starting prices or resident-specific rates. Unknown prices can appear among raw
candidates but cannot establish affordability. Family or group budgets need clarification.

When status is insufficient_evidence, use reason and missing, not the diagnostic
candidate lists. The final results list is empty. A fallback means the snapshot cannot
support this request, not that the attraction or service does not exist.

## How to review results

[relevance.csv](../evaluation/relevance.csv) contains ten questions and initial review
pointers from the corpus. They are examples for inspection, not exhaustive labels or
human-approved ground truth. The search never uses those pointers for ranking.
[retrieval_comparison.csv](../evaluation/retrieval_comparison.csv) has one row per
question and candidate ID, or a single empty candidate row for a rejected question.
Sort each question by semantic_rank, bm25_rank, rrf_rank or final_rank, dropping
empty ranks. The standalone statuses apply the same evidence rules to each raw list.
Raw candidates may appear even when the final answer must be withheld.

Times are milliseconds from a single local run. Semantic includes query embedding and
Chroma search, BM25 includes tokenization and scoring. Hybrid is end-to-end retrieval
including shared checks, both searches, fusion and selection. Times repeat per candidate.
Do not sum across rows. Blank component times mean the method was skipped. Initialization,
CSV writing, comparison-only diagnostics and text generation are excluded.

The initial thresholds are engineering choices. BM25 zero indicates no positive match.
RRF 60 dampens differences between nearby ranks. The 12% preference step and 80% overlap
cutoff are provisional, designed to favor preferences and remove near copies without
discarding complementary pages. No similarity or RRF confidence cutoff was fitted.
Shortlists can miss paraphrases, novel activities or out-of-scope topics. Evaluate
against independently reviewed examples before tuning or claiming performance.
