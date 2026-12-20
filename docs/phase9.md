# Reproducing the reliability checks and reviewing evidence

Phase 8 is archived in baseline_phase8.zip with a separate SHA-256 file. Both are read-only. Verify the digest before relying on the archive. This is a local, tamper-evident snapshot. Anyone with administrative access could replace both files. Do not distribute the local reviewer directory.

## Running locally

```powershell
$env:TRIPSHIFT_LOCAL_REVIEW = '1'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Open Behind the AI → Review AI Answers. Open the generated .tripshift/reviewer.code file from the project in VS Code and paste its value into the password field. Keep it private. Do not enter a provider key. Omit the environment setting for ordinary read-only operation. Never expose a reviewer server through a tunnel or reverse proxy. The gate checks the local mode, bind address, browser host, forwarding headers and a random local access code.

The separate review queue covers the original Phase 8 worksheets. Review five claims and check each attached citation, approve or flag 27 expected document sets, then assess two answers from 0 to 2. Requires further review stays outside the faithfulness denominator. Reviewer notes and revisions stay in the local .tripshift/reviews.db database. Reset adds a new version. Save and next records a decision. Update evaluation results publishes the current revisions to the dashboard and HTML download locally, without generation or relabeling the benchmark. Original worksheets and the historical report remain unchanged. Phase 9 live observations are reported separately and do not inherit human labels.

## Assisted review

The [review guide](../evaluation/assisted_review.html) contains all 34 Phase 8 tasks without reviewer notes or decisions. It uses the saved source summaries and captured answers. A question with no generated answer is identified explicitly. A failed model call or an incorrect local answer does not automatically invalidate a document set.

In Review AI Answers, use **Next flagged** in Expected documents to examine disputed sets. The suggestion is shown separately from your choices. **Approve suggestion and next** records exactly one explicit decision, including the suggested citation verdict for a claim. Leave the manual controls blank when using that button. Alternatively, choose your own rating, check citation support for a decided claim, and use **Save and next**. A rating of Requires further review is unresolved. To change an existing decision, edit it manually or reset the individual item. **Update evaluation results** recalculates the published human results using only saved decisions.

Suggestions are bound to task fingerprints and frozen source inputs. If the evidence changes, re-evaluate the affected recommendations before generating another guide. The command `python -m src.review_guide` renders the existing suggestions locally. It neither contacts a model nor changes human decisions.

## Local commands

```powershell
$env:HF_HUB_OFFLINE = '1'
.\.venv\Scripts\python.exe -m src.phase9
.\.venv\Scripts\python.exe -m src.comparison
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Use these commands for Phase 9 instead of the original Phase 8 snapshot writer. The comparison reads saved verification results. Browser smoke checks use Chrome and Playwright with tests/phase9_smoke.py. The test unlocks the local review and publishes saved decisions, so complete any intended edits before running it.

The same 11 positive development cases, 7 complete recall sets and 8 expected negative cases use the original metric definitions. Two additional development conversations exercise trip memory. The six held-out questions were excluded from selection. Two previously successful held-out questions were used as fixed runtime probes after the ranking decision, without retuning. Scores use provisional labels. One source in a five-slot list still contributes 20% precision. The original full benchmark ceiling of 46.25% applies to a different population than the paired development results.

The former setting filter read a request for indoor alternatives as simultaneously requiring outdoor activities. Literal matching then removed candidates for age and free-entry qualifiers. The learning gate discarded a gallery passage solely because of its activity category. The repaired version recognizes exclusion phrasing and experience evidence while retaining city, verified pricing, and support checks. Unknown suitability is not an age guarantee. A semantic-first trial used the same union, scoring each hit by 1/(semantic rank + 1) and placing keyword-only hits at nominal rank 11 before preference multipliers. Results in evaluation/phase9/rankings.csv favored repaired hybrid on precision, recall and MRR. Search was slightly slower on this run. Baseline and new timings are single runs.

## Runtime limits

The local configuration uses OPENROUTER_MODEL and OPENROUTER_FALLBACK_MODEL. Clear the second setting to disable alternate attempts. Both must use free routes. Model-specific output ceilings are in src/llm.py. The production adapter uses JSON responses, source-bound validation, no SDK retries and no automatic provider substitution. It waits at least 0.6 seconds before an alternate. Retry-After above three seconds stops failover for the question. Authorization and credit errors stop immediately. The 12-second HTTP timeout is a transport inactivity limit, not a wall-clock SLA. An active connection can run longer. An observed truncated request ran for 34.50 seconds before the alternate was rate-limited. No hidden reasoning or credentials are saved.

The one-shot runtime verification used src.verify_runtime with the production graph. Five exclusive reservation files in evaluation/phase9 prevent additional model attempts. Do not clear those files on refresh. The order was Q25, Q26, Q02, Q01, Q03. The final slot went to Q01 failover, leaving Q03 unattempted. Three successful answers contained nine matching links. A fourth request returned three validated links to local excerpts. Its latency is included in end-user times only. No generation quality judgments are implied by a valid URL. A different question mix, models, time of day and provider capacity prevent attributing changes to a single factor.

## Recording checklist

Load a sample before recording to warm the local model. Vancouver → Rescue My Trip → Ask TripShift → What if it rains instead? → Which of those is cheaper? exercises group prices without a model call. Show supporting sources, try an unsupported destination and inspect AI Performance. For optional live generation the short science question in Miami succeeded during verification. Be prepared for provider outages and the labeled retrieval-only path. Keep the local reviewer code and any notes off camera.
