# TripShift AI release readiness

**20 December 2026 · NEEDS ATTENTION** for release. The local demonstration can proceed with caveats. The claim that all 34 reviews have been published fails verification. Do not distribute the working directory.

Scope covers the supplied Gen Academy Week 2 Track 2 project brief, the original project goals, and the existing Phase 8 and Phase 9 evaluation protocols. No external course grading rubric was assumed. No new provider requests were made. The evaluation does not change source labels, ranking, refusal rules or the production index.

## Human decisions and dashboard

| Requirement | Status | Evidence |
|---|---|---|
| Complete 34 reviews | FAIL | 6 current nonempty decisions, 28 outstanding. Seven distinct task keys were touched. One was reset. |
| Publish all 34 reviews | FAIL | Only the first two Q25 claims are in the published snapshot. |
| Dashboard agrees with published decisions | PASS | Chrome verified the claim count, provisional score, pending relevance and coverage, and zero approved label sets. The downloaded HTML included the same reviewed count. |
| Independent human assessment of relevance labels | NEEDS ATTENTION | No decisions for Q01–Q27. All retrieval scores use the original provisional sets. |
| Human review storage and isolation | PASS | SQLite integrity check passed. All task keys matched. Save, reset, override and publication were exercised with isolated test storage. |

The local history contained ten revisions, with publication through revision four. The original three CSV review worksheets had no human ratings. Saved ratings are distinct from published metrics. No suggestions, prior AI estimates or missing decisions were counted as human evidence.

| Human metric | Published | Current saved decisions |
|---|---|---|
| Claim review coverage | 2/5 | 5/5 |
| Faithfulness | 2/2 supported, target pending | 5/5 supported, unpublished aggregate |
| Citation support | 2/2 adjudicated | 5/5 |
| Citation coverage | Pending | 5/5 |
| Expected document sets | 0/27 | 0/27 |
| Answer relevance | 0/2 | Q26 rated 2/2. Q25 reset. |

These are five statements from **two** Phase 8 generated answers. None of these judgments establishes the quality of newer answers. The dashboard’s 100% faithfulness value describes the two published claims only. Its Pending status is correct.

In **Behind the AI → Review AI Answers**, check whether a different local installation or backup contains later decisions. Otherwise complete Expected documents for Q01–Q27 and Answer relevance for Q25. Check the saved claims and Q26, then choose **Update evaluation results**. Verify coverage by stream. A completed label correction is distinct from an approved document set. Do not alter the original reference sets to improve the score. Revisit Q05, Q07, Q11 and Q21 for evidence scope.

## Retrieval and routing

| Measure | Phase 8 overall | Phase 8 development | Phase 9 development | Final held-out replay |
|---|---:|---:|---:|---:|
| Positive questions | 16 | 11 | 11 | 5 |
| Hybrid Precision@5 | 28.75% | 32.73% | 47.27% | 20.00% |
| Hybrid Recall@5 | 81.67% (12) | 68.57% (7) | 97.14% (7) | 100% (5) |
| Hybrid Hit@5 | 81.25% | 72.73% | 100% | 100% |
| Hybrid MRR@5 | 0.813 | 0.727 | 1.000 | 1.000 |
| Correct pre-generation refusals | 8/9 | 7/8 | 8/8 | 1/1 |

Only the middle two columns are a paired optimization comparison. Precision gained 14.55 percentage points and Hit gained 27.27 points on development. False refusals fell from four to zero out of eleven. Mean development hybrid retrieval rose from 15.05 to 19.77 ms. No full-corpus rerun was substituted for a controlled comparison.

The archived SHA-256 matched. The question file, ground truth, document snapshot and chunks were byte-identical to the archive. The [locked split replay](../evaluation/release_heldout.json) used the existing evaluator with no tuning or network generation. Q22–Q26 each have one labeled relevant document. Each method put it first on all five. Mean retrieval times were 0.29 ms for keyword, 14.80 ms for semantic and 16.35 ms for hybrid. Branch times exclude shared setup. All five requests reached the generation boundary. Q27 correctly declined unknown admission pricing. The offline stop simulated an unavailable provider and produced 11 valid excerpt links. These are not new AI answers. The six held-out cases have been used previously, so this is a regression check rather than fresh blind evidence.

The precision denominator is five including empty slots. This caps the held-out score at 20% and the historical full-set score at 46.25% with these labels. The 90% goal remains **FAIL** on that definition. Perfect Hit@5 means evidence was found once per question. It cannot replace precision.

## Week 2 checklist

| Requirement | Status | Evidence and limits |
|---|---|---|
| Python, Streamlit, LangChain and LangGraph | PASS | Existing application and graph tests run with the actual local retriever and controlled generation. |
| Official-source ingestion, cleaning and metadata | PASS | 30 source pages from 14 domains, 25 activities, 12 Vancouver and 13 Miami. Ingestion tests reproduce the snapshot. One failed page excluded. No fresh website audit. |
| Chunking and local embeddings | PASS | 30 short records, one chunk per document. 37–151 tokens including special tokens, 256-token model limit, zero truncations and missing metadata. |
| Persistent Chroma and hybrid retrieval | PASS | tripshift_travel contains 30 finite normalized 384-dimensional MiniLM vectors. Retriever checks IDs, text and metadata. Tests cover filters, incremental indexing, deduplication and repeated reads. |
| Grounded answers, clickable sources and evidence panel | PASS | Rechecked 6/6 Phase 8 and 9/9 Phase 9 generated-answer links against retrieved metadata. Three additional Phase 9 source-only links matched. This does not verify current URL availability or entailment. |
| Unsupported request handling | PASS | All eight development refusals and the held-out price refusal passed. Additional guard tests use mocks. |
| Live generation and fallback reliability | NEEDS ATTENTION | Recorded Phase 9 performance is below production expectations. A labeled evidence-only path and retry handling were tested. No new live authentication or availability check. |
| Conversation, traveler context and follow-ups | PASS | Tests cover context retention, group prices, unknown prices, reset, isolation, replacement and date changes. Session memory ends on reload. |
| Weather, simulator and itinerary comparison | PASS | Tests cover both samples, disruptions, conflict handling, readiness, missing forecasts, currencies and HTML export. No new live forecast verification. |
| Budget, opening hours and family advice | NEEDS ATTENTION | 15 of 25 activities lack adult prices, 15 lack child prices, 16 lack hours and 19 lack family information. Never infer free entry or safety from missing data. |
| Evaluation dashboard, local review and downloads | PASS | Rendering, local persistence, review isolation, citation checks and report download verified. Completion of the review work is assessed separately. |
| Faithfulness ≥95% | NEEDS ATTENTION | Published coverage is incomplete. Five saved claim decisions cannot establish general reliability. |
| Citation validity 100% | PASS | All displayed links in the two recorded live samples matched. Repeated links are counted as displayed, not as independent sources. |
| Average successful AI answer under 10 seconds | PASS | 4.24 s for two Phase 8 answers and 4.50 s for three Phase 9 answers. |
| End-to-end user experience under 10 seconds | FAIL | Phase 9 averaged 12.19 s across all four user requests, including one slow evidence-only response. |

Phase 8 yielded two answers in nine attempts. Phase 9 yielded three in five attempts. One primary output was truncated and the alternate was rate limited, giving a 35.27 s source-only path. The short samples differ in questions and configuration. All four Phase 9 requests received some usable content. Model success was 60%, not 100%. Free model availability can change, and an HTTP inactivity timeout is not a hard wall-clock cap. OpenRouter requires an individual credential for live generation. Without one, factual information can still be shown from local sources. No booking, waiting-time, opening or weather guarantee is supported. Weather simulations are hypothetical. Only Vancouver and Miami are supported.

## Installation and privacy

| Requirement | Status | Findings |
|---|---|---|
| Maintainer regression suite | PASS | 67 passed, no failures or errors in 20.52 s. Mocked model tests are excluded from live measurements. |
| Clean installation and local launch | PASS | Isolated Windows Python 3.12.16 environment, 140 compatible packages, new index and separate temporary server. Chrome opened the landing page, Vancouver sample and AI Performance. Reviewer access stayed disabled and a question returned labeled sources without a key. |
| Clean-copy test portability | NEEDS ATTENTION | 66 passed and one error in 20.65 s. test_phase9.Reliability.test_baseline requires the ignored baseline_phase8.zip. Keep the integrity test. Arrange a separately audited copy of the matching archive for maintainers who need full verification. |
| Privacy of a whole-folder release | FAIL | .env and openrouter_key.txt both contain the active credential. .tripshift holds a private access code, review history and possibly notes. Never share a working-directory ZIP. |
| Candidate files and exclusion rules | PASS | No matching active credential, private reviewer code, common key patterns, local user paths or email patterns found in 183 scanned files or 65 archive entries. The ignore rules were checked in a temporary repository. This was a pattern scan, not OCR or proof of absence of all personal data. |
| Git history and historical exposure | NEEDS ATTENTION | No Git repository was present in the project. No history or external copies could be audited. Nothing was published. |

The initial README command failed with Windows cloud-file error 396 when uv attempted hardlinks. Copy mode succeeded. The [revised setup](../README.md) includes the index build. The clean run used a fresh virtual environment and fresh Chroma database under the same Windows account, with access to the existing model/package caches. First-time network downloads, a different OS and fresh OpenRouter credentials were not verified. The new index took 99.81 seconds to build. Its three demo searches completed. No private .env, local review history, existing index or archived baseline was copied into the runtime test directory.

A fresh installation will not inherit published reviews. To share assessment evidence use a reviewed, non-sensitive summary such as this one. Do not copy the reviewer database or code. Remove the redundant plaintext key copy securely after confirming it is no longer needed. Rotate credentials if they may have been exposed. Review external backups and cloud sync separately. The scan does not audit external services.

## Decision

Keep the project local until human coverage is reconciled, credentials are isolated, and the clean-copy testing requirement has a documented distribution plan. Demonstrate the deterministic itinerary, local retrieval and verified sources first. Disclose the free-provider and benchmark limitations. The original app features are present. The performance and review requirements above remain open.

Evidence files include [held-out rankings](../evaluation/release_heldout.csv), [routing checks](../evaluation/release_heldout.json), [development comparison](../evaluation/phase9/comparison.csv) and [recorded reliability](../evaluation/phase9/reliability.json). Maintainers with the archive and review database can replay the offline assessment with `python -m evaluation.release_check`. It writes only the two release_heldout files. The published ratings are machine-local, so their counts can change after this report.
