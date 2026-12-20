# TripShift AI

**When Plans Change, Your Trip Doesn't Have To.**

Gen Academy · Mastering Agentic AI Bootcamp · Week 2 · Track 2  
Ramya Kalyanaraman · Insights Architect · Built with ChatGPT, Codex and VS Code

I built TripShift AI to help travelers adapt existing vacation plans when weather disrupts a day in Vancouver or Miami. It keeps suitable stops, moves activities into available slots, suggests evidence-backed replacements and flags uncertain decisions for review.

![TripShift AI with Vancouver and Miami sample trips](docs/screenshots/home-1280.jpg)

[Project documentation](TripShift_AI_Week2_Project_Documentation.docx) · [Evaluation summary](TripShift_AI_Evaluation_Summary.pdf) · [Source coverage](docs/corpus_summary.md)

**Status** — Local Windows demonstration. No public deployment or GitHub publication yet. Add the repository and Loom links after publication.

## Run locally on Windows

Use Python 3.12 and [uv](https://docs.astral.sh/uv/) in PowerShell from the folder containing `app.py`. With uv on PATH, run the following. If installed in your home directory, replace `uv` with `& "$HOME\.local\bin\uv.exe"`. Copy mode avoids hardlink issues in synced folders. The first installation needs package and Hugging Face access unless the dependencies and pinned model are cached.

```powershell
uv venv --python 3.12 .venv
uv pip install --link-mode copy --python .venv\Scripts\python.exe -r requirements.txt
uv pip check --python .venv\Scripts\python.exe
.\.venv\Scripts\python.exe -m src.build_index --search
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Open [localhost](http://127.0.0.1:8501). Stop with Ctrl+C. Restart with only the last command. The persistent index is independent of Streamlit.

### Optional live services

The sample trips, simulation, local search, costs and source excerpts work without an API key. Open-Meteo needs an internet connection. To enable live generation, create a private configuration only if it does not exist.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

Edit the private file locally. Set `OPENROUTER_API_KEY` to your own credential, `OPENROUTER_MODEL` to `nvidia/nemotron-3.5-super-vl:free` and `OPENROUTER_FALLBACK_MODEL` to `liquid/lfm-3-1.7b:free` to match Phase 9. Restart Streamlit. Leave the alternate blank to disable it. Free routes can change or become unavailable. Do not paste credentials into the app, documentation, screenshots or terminal commands. Use anonymous examples only. Generation sends the request and selected evidence to OpenRouter.

## Walk through a trip

1. **Home** opens either five-day sample. **Plan my trip** collects dates, travelers, age preferences, access needs, interests and a local activity budget. Choose activities or paste one per line, for example `1 | morning | Stanley Park`.
2. **My Trip** shows the plan, readiness and weather. The live daily window includes today and the next 15 days. Simulation is labeled separately.
3. **Rescue My Trip** applies selected conditions. Inspect Keep, Move, Replace and Review decisions. Expand the reasons and download the revised HTML. Readiness counts resolved activities divided by planned activities. Unknown prices remain outside known subtotals.
4. **Ask TripShift** supports questions like “Which of those is cheaper?” Expand the official sources. The chat view retains up to 16 exchanges in session. **New Trip** clears the active context.
5. **Behind the AI** includes the Knowledge Base, Retrieval Explorer, AI Performance and a [local reviewer](docs/phase9.md). Reopening the dashboard uses saved measurements.

| Day-by-day changes | Follow-up and citations |
| --- | --- |
| ![Vancouver changes](docs/screenshots/timeline-1280.jpg) | ![Budget conversation with official links](docs/screenshots/chat-1280.jpg) |

## Architecture

```mermaid
flowchart TD
    A[Reviewed official pages] --> B[Ingestion and LangChain chunks]
    B --> C[Local MiniLM embeddings] --> D[Persistent ChromaDB]
    B --> E[BM25 keywords]
    D --> F[Hybrid retrieval and filters]
    E --> F
    U[Streamlit and session memory] --> G[LangGraph question workflow]
    G --> F --> H{Enough evidence?}
    H -->|No| I[Local explanation]
    H -->|Yes| J[OpenRouter and eligible free alternate]
    J --> K[Validate selections and map citations]
    J -->|Unavailable| L[Verified excerpts]
    K -->|Invalid| L
    K -->|Valid| U
    I --> U
    L --> U
    M[Open-Meteo or simulation] --> N[Python scheduling and budget]
    N --> U
    N --> F
    O[Saved benchmark and published SQLite reviews] --> P[AI Performance]
```

The reviewed corpus has 30 pages on 14 official domains covering 12 Vancouver and 13 Miami activities. Heading-aware chunks stay within the model limit. All 30 fit intact at 37–151 tokens. MiniLM produces 384-dimensional vectors. BM25 and semantic search each return up to ten candidates. Reciprocal rank fusion uses a constant of 60. Filtering, evidence checks and reranking return up to five distinct chunks. Python attaches official links from the retrieved metadata.

[Ingestion and refresh](docs/data_dictionary.md) · [Chunking](docs/chunking_strategy.md) · [Embeddings](docs/embedding_strategy.md) · [LangGraph](docs/langgraph_workflow.md) · [Phase 9 changes](docs/phase9.md) · [Weather rules](docs/disruption_logic.md) · [Costs](docs/budget_methodology.md)

## Evaluation

The 27 questions include 21 development cases and six previously used regression cases. Expected document sets remain provisional. Retrieval scores use distinct documents. Precision divides by five even with fewer matches. Recall uses sufficiently complete labels. Hit requires at least one relevant document. MRR rewards early placement.

| Measure | Original development | Improved development | Held-out replay |
| --- | ---: | ---: | ---: |
| Precision@5 | 32.73% | 47.27% | 20% |
| Recall@5 | 68.57% | 97.14% | 100% |
| Hit@5 | 72.73% | 100% | 100% |
| MRR@5 | 0.727 | 1.000 | 1.000 |
| Correct refusals | 87.50% | 100% | 100% |
| False refusals | 36.36% | 0% | 0% |
| Mean hybrid search | 15.05 ms | 19.77 ms | 16.35 ms |

The matched development set has 11 positive cases, seven recall cases, eight expected refusals and two additional conversations. In the replay each of five positive questions had one labeled source, so 20% was the precision ceiling. The sixth correctly refused unknown pricing. The 90% Precision@5 target remains unmet. This was a regression check, not a blind study.

Phase 9 recorded three validated generations from five free attempts (60%), covering three of four questions (75%). One truncation and one rate limit led to a retrieval-only response. All four requests delivered information. Successful responses averaged 4.50 seconds. The overall mean was 12.19 seconds, above the under-10-second goal. All nine AI links were valid. Verification cost $0.00. Link validity alone cannot establish faithfulness.

[Development comparison](evaluation/phase9/comparison.csv) · [Regression results](evaluation/release_heldout.json) · [Live reliability](evaluation/phase9/reliability.json) · [Metric definitions](docs/evaluation_methodology.md)

## Human review and testing

At the documentation checkpoint, six of 34 decisions were confirmed locally. Five claims across two Phase 8 answers were supported (100% on this small sample against a 95% goal). Only two claims were published. Q26 received 2/2 for relevance. Q25 and all 27 expected source sets remain open. Clean installs do not inherit reviewer decisions.

Use [local reviewer mode](docs/phase9.md) on loopback only. Keep the access code private. Wait for a draft notice before refreshing. **Save and next** confirms your rating. **Approve suggestion and next** explicitly accepts a proposal. Resolve drafts before **Update evaluation results**. Publishing reads saved decisions locally without a model call. Back up the private database before moving the project.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

After building the index, 70/70 tests passed in the workspace and 70/70 in a fresh Windows installation with 140 compatible packages and local caches. Keep `.gitattributes`, `baseline_phase8.sha256`, the public manifest and frozen records intact. Tests check 29 records and the historical ZIP if present. Never distribute the private archive.

## Sources and limitations

Official publishers own their source material. The [manifest](data/processed/source_manifest.csv) records source URLs and dates. Examples include [Destination Vancouver](https://www.destinationvancouver.com/things-to-do/listings/science-world), [Miami Children’s Museum](https://www.miamichildrensmuseum.org/plan-your-visit), [Frost Science](https://www.frostscience.org/plan-your-day/) and [Zoo Miami](https://www.zoomiami.org/pricing). Weather data comes from [Open-Meteo](https://open-meteo.com/). See [photography credits](docs/photography.md) for the Unsplash images.

Only Vancouver and Miami are covered. Prices, hours and family details may be missing or change. Verify details with the venue. Daily weather and readiness cannot guarantee safety or availability. Memory is session-based. There are no bookings. Free-model reliability, broader human review, other operating systems and public deployment require further testing.

Keep `.env`, `.tripshift/`, local indexes, environments, logs and backups private. Never publish the working directory wholesale. The earlier scan of 188 candidate files found no sensitive matches and 13 exclusion checks passed. Scans cannot detect every possible disclosure. Review new files and screenshots before sharing.
