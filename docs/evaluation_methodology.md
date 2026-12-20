# How TripShift is evaluated

Open Behind the AI → AI Performance. The dashboard reads files in evaluation and never starts a model request. The HTML report is portable. The CSVs preserve precision beyond the rounded display.

## Reproduction

Use PowerShell in the project root with the existing local index and MiniLM cache. Back up evaluation before a new run if comparing snapshots. No installation, embedding rebuild or web ingestion is required.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:ANONYMIZED_TELEMETRY = 'False'
$env:LANGCHAIN_TRACING_V2 = 'false'
$env:LANGSMITH_TRACING = 'false'
$python = '.\.venv\Scripts\python.exe'
& $python -m src.evaluation dev
# Decide on the development configuration before using held-out cases.
& $python -m src.evaluation final
# After reviewer edits, rebuild reports only.
& $python -m src.evaluation report
& $python -m unittest discover -s tests -v
# Optional, requires local Streamlit on port 8501, Playwright and Chrome.
& $python tests\dashboard_smoke.py
```

The original Phase 4 retrieval_comparison.csv stays intact. baseline.csv records the first development run and is never replaced. The development command refreshes before_after_comparison.csv. The final command writes a warm comparison, a local routing snapshot and reports. The report command reuses compatible cached answers, including earlier failed calls to identical questions for the attempt log. Fingerprints check the cases, labels, processed corpus and backend modules. They exclude the reporting and benchmarking scripts. A changed corpus or backend requires a new local run. Keep old caches archived separately before a deliberate new experiment. Cache reservations prevent retries even after interruption. Never treat a stale attempt as a fresh model test.

## Question design and denominators

The 27 anonymous questions in test_questions.csv join ground_truth.csv by ID. The expected facts and document sets were curated by AI from stored official-source summaries before the comparison. They are proposals pending independent human review. The historical questions informed development only. Q22–Q27 were held out until after the decision on fusion. Five of them have positive relevance labels and one tests missing prices. Subsequent measurements on this same split are replications, not a new blind test.

For the main comparison there are 16 standalone positive cases. Nine expected refusals and two session tasks are separate. All three methods share the query, metadata eligibility, local corpus and five-document cutoff. Search generates up to ten candidate chunks per branch. BM25 uses positive scores and semantic search uses MiniLM/Chroma. Hybrid is the actual RRF 60 product result, including evidence checks and preference ranking. As a result, differences include the impact of post-filtering. They cannot be attributed to fusion alone. The ranking unit is a distinct source document in first-seen order. Two pages for one attraction can supply different facts. Overlapping chunks never earn additional credit.

- Precision@5 is the count of distinct labeled documents found in five slots divided by five, including empty slots. Unlabeled documents earn no credit. This was selected for the 90% retrieval goal before scoring. Its macro ceiling is the average of min(5, label count) / 5. Here that is 46.25%. Narrow factual questions often have only one correct page. Keep the original target visible and reconsider the benchmark design before adopting new goals.
- Hit@5 counts questions with at least one match. MRR@5 averages 1 / first relevant rank, or zero for misses. Neither substitutes for precision.
- Recall@5 divides hits by labeled documents, only for the 12 cases marked complete within the defined scope. Broad subjective cases are excluded. Completeness itself needs human verification.
- Scores are unweighted question averages. Category sizes are small. Differences are descriptive only. Times come from one local run, with no statistical significance claim.

## Development experiment and errors

The only trial parameter was RRF 60 versus 10 using identical development candidate lists and production selection. Q05 gained TS033. Precision rose from 18/55 to 19/55, Hit and MRR remained 8/11, and recall on complete labels stayed the same. A single slot on a provisionally labeled question did not justify changing production. No index writes occurred. All three methods ranked the expected document first on the five held-out positive questions.

BM25 performed better on Q01 precision than semantic search, while semantic rescued Q04 where BM25 returned nothing. On Q02 hybrid and keyword placed a science source first, ahead of semantic. Hybrid did not lead both alternatives overall. Inspect failure_analysis.csv for workflow failures and retrieval_results.csv for every rank list, including standalone misses. Check Q06 for mutually incompatible setting constraints, Q07 and Q10 for candidate loss, Q08 for a rejected learning source, and Q18 for ambiguous comparison intent.

## Workflow and timing

The offline pass runs the compiled graph with a boundary that stops before network generation. Such cases are pending and never timed as successful answers. A correct fallback must stop before the LLM with the expected reason. The denominator includes all nine negative cases. Q16 reached generation without declining a guarantee. No live guarantee was issued in that test. Four unnecessary refusals on positive cases are tracked separately. Q18 and Q19 use actual TripSession with isolated prior stops and simulated clear weather. The price test expects both documented family totals and an explicit cheaper option. The weather test expects a labeled heavy rain simulation with one impacted stop.

Startup measures imports and construction of the retriever in a new process. The first search is a separate untimed-for-relevance warmup. Warm keyword and vector times are branch costs within the same request. Hybrid includes shared parsing, filters and selection. The graph timer surrounds invoke, including validation. Generation is its internal model stage. The memory timer excludes context setup. Median uses the midpoint for even samples. P95 uses nearest rank. Local stops, failed attempts and live answers are separate. Average latency against 10 seconds covers only validated live answers. Two successes provide very limited evidence about reliability. Failure latency never improves that KPI.

## Live evaluation and cost

Optional explicit stages are `live`, `alternate`, `glm`, `nvidia` and `extended` in place of `report`. These stages may contact OpenRouter. No stage is called by the UI. The CLI checks the [OpenRouter catalog](https://openrouter.ai/api/v1/models) for zero pricing before model use. The existing LangChain client enforces free suffix, zero maximum token prices, no provider fallbacks and no retries. Each question has an exclusive cache file. There is a cap of nine reserved questions in this snapshot. Consecutive 429s stop a stage. A zero estimate assumes catalog rates at request time. Missing provider billing is never reported as an actual charge.

Seven requests at the production 600-token limit yielded five HTTP 429 errors and two length errors. The configured Gemma route was tried first. Alternate free routes were Liquid, GLM and NVIDIA. Only the separate NVIDIA 3,000-token trial on Q25 and Q26 produced usable answers. These were different questions, so the allowance change cannot be credited with a causal improvement. The application still defaults to 600. Reported tokens and per-answer cost cover only the two successful responses. The entire run was estimated at USD 0.00. No paid requests, credit purchases or automatic top-ups were needed.

## Independent review

1. In label_review.csv, check each proposed set against travel_documents.json and original official links. Set status to Approved only after verification. Record proposed corrections in notes. If changing ground_truth.csv, archive the original run, rerun development and final, and avoid treating revised labels as an untouched blind sample.
2. In claim_review.csv, compare the atomic claim to the passage and URL in context. Check location, conditions, age, dates, currency and qualifiers. Use final_status Supported, Unsupported, Contradicted or Requires manual review. Unsupported lacks sufficient evidence and Contradicted conflicts with the evidence. The latter two count against faithfulness. Unresolved items stay outside its denominator and remain visible in coverage. Faithfulness equals Supported / all adjudicated claims. The KPI stays pending until all claims are reviewed.
3. For each claim separately enter citation_support Yes or No based on whether the attached source establishes it. Reference presence alone does not count. Citation support uses reviewed references. Coverage uses supported claims / all citation-requiring claims once fully reviewed. Both live answers have one reference per fact, so these denominators coincide after review. Link validity checks every displayed Markdown link including repeated name, suggestion and fact links against the retrieved position, chunk, document and stored URL. It does not test whether the website is currently online.
4. In answer_review.csv, score relevance_0_to_2 as 2 for a direct, useful answer respecting all constraints, 1 for partial help or a missing preference, 0 for off-topic, misleading or conflicting answers. Add notes and run report. No model is called. The two live answers have AI-proposed full relevance. The five source-specific claims have AI-proposed support. These qualitative estimates may miss ambiguity, incomplete claims and source changes. They are never counted as human decisions.
5. Annotation proposals are bound to the exact cached response files. New answers receive preliminary sentence segmentation. Review compound statements for multiple facts, split them in the annotation source before scoring, and verify coverage. No free-text similarity threshold is used as proof. The rendered product selects source lines through a model-generated plan, so its factual claims differ from unconstrained model prose. No private reasoning or authorization data is included in the exports.
