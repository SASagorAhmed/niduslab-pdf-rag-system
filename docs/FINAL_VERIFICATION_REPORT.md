# NidusLab final verification and regression audit

Completed on 10 December 2026. Phase 13 awaits approval. **Local regression passed. Live answer-bank verification failed.**

## Phase Objective

Exercise the original PDF through extraction, indexing, retrieval, calculation, answer generation, citation rendering and conversation history.

## Why This Phase Was Necessary

The table, figure and history enhancements added routes that bypass the original generator under specific conditions. The final audit checks those paths and the assessment endpoint together.

## Technologies and Libraries Used

PyMuPDF, the existing transcription audit, MiniLM, ChromaDB, FastAPI TestClient, pytest, Playwright Chromium, Gemini and Aiven MySQL.

## Technical Explanation of How It Works

For retrieval, rank counts the first child linked to the designated complete parent. For answer grading, a response had to answer the requested point, preserve numerical qualifiers and supply a relevant citation where required. HTTP failures count as failures even when the error message is safe. Unsupported prompts count as passes only when the application abstains. The question bank uses the 78 frozen cases and 11 historical figure probes.

## Architecture and Data Flow

Original PDF → transcription-v2 records and child segments → copied ChromaDB → evidence gate → generator or Python → citation projection → companion chat and PDF viewer.

## Implementation Details

- Explicit figure numbers now select the corresponding indexed child for the companion answer context when the evidence gate permits it. This addresses low ranking for broad numbered-figure prompts. The existing hard unsupported-detail refusal remains in effect.
- The companion falls back to the validated local calculator for standalone house-price and ROC-difference requests when Gemini intent classification fails. Contextual calculations retain their existing checks.
- Added three targeted regression cases. The assessment endpoint kept the original response keys and source fields.

## Important Configuration and Parameters

The audit used transcription-v2, the existing MiniLM and reranker, the configured Gemini account, and the verified Aiven TLS configuration. Browser tests used loopback servers. Data checks ran against a disposable ChromaDB copy.

## Input and Output Files

- [Full question bank with expected and actual answers, sources and failure reasons](../backend/evaluation/final_question_bank_graded.json)
- [Content and metadata audit](../backend/evaluation/final_content.json) and [index integrity](../backend/evaluation/final_integrity.json)
- [Per-table retrieval, full rows and headings](../backend/evaluation/final_table_retrieval.json) and [local table responses](../tmp/final-table-local.jsonl)
- [Per-figure ranking](../backend/evaluation/final_figure_retrieval.json), [live figure responses](../tmp/final-figure-answers.jsonl) and [post-fix named-figure selection](../tmp/final-named-figure-retest.json)
- [Calculator and contract retest](../tmp/final-calculator-retest.json) and [real-backend browser artifacts](../frontend/test-results/final-confirmed/)

## Actual Results and Statistics

### PDF, text, chunks and formulas

All 48 pages rendered. The original checksum is `0ad5b52fa4b2788ce6e1d288882eab3b000ba5b307be7e7d0881de3834ab954e`. The independent transcription recheck accounted for 724 content blocks, 47 running headers or folios, 112 text records, 15 tables, 18 figures, four numbered formulas, three prose relations and ten worked examples. The historical v1 recheck reproduced its three expected transcription discrepancies. The active v2 correction and alignment audit passed, including all 177 parent links and chunk boundaries. Index checks matched all 177 original 384-dimensional vectors, documents and metadata. The full regression also exercised embedding consistency and retrieval, and no canonical data rebuild was needed.

### Tables

The 15 tables passed the browser inventory with every header, row, caption and PDF destination compared against the approved records. The two exact cell questions per table returned the correct data and citation, including confusion matrix axes and duplicated labels. The table rerun checks 321 cells using the independent transcription. For Table 1.2.1 the historical extraction and text comparison is intentionally different from active v2 at the approved `m²` correction. The active correction audit passed.

| Table | PDF / printed | Correct local cell answers | Target selected among seven retrieval probes |
|---|---:|---:|---:|
| 1.2.1 | 6 / 2 | 2/2 | 7/7 |
| 1.3.1 | 7 / 3 | 2/2 | 7/7 |
| 2.3.1 | 13 / 9 | 2/2 | 7/7 |
| 3.5.1 | 18 / 14 | 2/2 | 7/7 |
| 4.4.1 | 22 / 18 | 2/2 | 7/7 |
| 5.3.1 | 25 / 21 | 2/2 | 7/7 |
| 5.3.2 | 26 / 22 | 2/2 | 6/7 |
| 5.5.1 | 28 / 24 | 2/2 | 7/7 |
| 6.1.1 | 30 / 26 | 2/2 | 7/7 |
| 6.2.1 | 31 / 27 | 2/2 | 7/7 |
| 7.2.1 | 35 / 31 | 2/2 | 7/7 |
| 7.3.1 | 36 / 32 | 2/2 | 7/7 |
| 8.2.1 | 40 / 36 | 2/2 | 7/7 |
| 9.3.1 | 46 / 42 | 2/2 | 7/7 |
| A.1.1 | 47 / 43 | 2/2 | 7/7 |

Hybrid top five returned 88/105 designated table parents, reranking returned 97/105, and the application evidence planner reached 104/105. Six of seven extra Ridge/Lasso probes returned a cited answer during the simulated intent outage. The indirect shrinkage prompt required the unavailable provider.

### Figures

Visually rechecked the original plots and diagrams, including axes, legend labels, caption placement, decision paths and figure division on shared pages. All 18 verified images returned PNG and decoded to distinct crops. The four known unprinted or approximate details remain flagged. The browser tested actual rendering of both page-27 crops and mobile fallback while preserving the source page.

| Figure | Viewer / printed | Checked visual evidence |
|---|---:|---|
| 1.5.1 | 8 / 4 | Workflow and feedback arrows |
| 2.2.1 | 12 / 8 | Gaussian means and spreads, correlation, axes |
| 2.3.1 | 13 / 9 | Learning rates and smooth versus zigzag path |
| 3.2.1 | 16 / 12 | Fit coefficients, axes and residuals |
| 3.3.1 | 17 / 13 | Degrees 1, 3, 12 and underlying pattern |
| 3.4.1 | 18 / 14 | Bias, variance, U-shaped test error and unnumbered sweet spot |
| 4.1.1 | 21 / 17 | Sigmoid midpoint and probability boundary |
| 5.2.1 | 25 / 21 | Rotating validation fold and score average |
| 5.3.1 | 27 / 23 | 0.86 and 0.95 AUC, k = 15, axes and diagonal |
| 5.5.1 | 27 / 23 | Training and validation loss, approximate early-stop location |
| 6.1.1 | 29 / 25 | k = 1, 15, 75 and boundary complexity |
| 7.1.1 | 33 / 29 | Four loan decisions and strict thresholds |
| 7.1.2 | 34 / 30 | Impurity peaks and labelled measures |
| 7.3.1 | 36 / 32 | Circled support vectors and curved kernel boundary |
| 8.1.1 | 39 / 35 | Layer sizes and 46 parameters |
| 8.2.1 | 39 / 35 | Activation curves, unlabelled negative-side slope |
| 9.1.1 | 43 / 39 | Centroid marker and iterations 1, 2 and 10 |
| 9.3.1 | 45 / 41 | Principal axes and approximate 90% variance crossing |

For the 18 original description-based probes, hybrid top five was 18/18 and reranking was 18/18. For the 18 additional number-only probes, hybrid top five was 8/18 and reranking was 9/18. Combined Recall@1/3/5 and MRR were 50.00% / 63.89% / 72.22% / 0.593149 for hybrid and 72.22% / 75.00% / 75.00% / 0.748400 for reranking. The new exact-label evidence path selected 18/18 in the isolated retest. That is an evidence-selection result. The live figure generator returned 10 answers in 36 attempts, with 19 HTTP 429 outcomes, one invalid model reply, four model abstentions and two gate refusals.

## Testing Methodology and Actual Test Results

| Run | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Final offline pytest | 158 | 0 | 11 |
| Real-backend Playwright | 16 | 0 | 0 |
| Opt-in Aiven and Gemini smoke | 7 | 0 | 0 |
| Graded live companion answer bank | 18 | 71 | 0 |

The three regression suites total 181 passes and 11 skip events across 192 executions. The answer bank is a separate scored evaluation. Table and figure probes overlap some bank topics and are reported separately. Production build succeeded.

**Conversation and history.** The final suite exercised contextual references, pronouns, topic changes and expiry, clarification and reload, persisted citations, ownership, rename/delete, export, and reconnect. Browser runs mix mocked chat replies with real PDF and API requests. Six opt-in Aiven tests used the configured service and isolated test data. One Gemini SDK smoke test passed. Full live conversation quality remains provider-dependent.

**Calculations.** The post-fix integration ran three calculations through both routes under a simulated HTTP 429 from intent classification, including $179,500, the book's input substitution giving $220,000 and the 0.09 ROC difference. Scenario tests also cover changed gradient inputs, strict loan thresholds and missing inputs. Arithmetic remained in existing Python methods.

**Citations.** All 15 emitted citations from the 89-request bank matched active source metadata. Metadata accuracy and answer accuracy are separate. Both browser and local integration verified viewer page navigation and the unchanged two-key assessment response.

The post-fix live recheck returned HTTP 200 for all ten prompts, including all four assessment questions, the named activation figure, conversational follow-ups, clarification and unsupported-question rejection. The four assessment answers cited PDF pages 47, 33, 18 and 16. A separate failure-focused retry reproduced the T01 citation rejection, the T02 rubric omission, the P07 wording qualification and the P08 false refusal. The exact PCA bar-value prompt was correctly blocked. [Focused live recheck](../tmp/final-live-rechecks.jsonl) · [Failure-focused recheck](../tmp/final-live-failure-retests.jsonl).

## Problems Encountered

Of 89 live companion requests, 68 returned HTTP 502. The breakdown was 65 intent-service failures, two generation-service failures and one citation rejection. The independent live figure run directly observed HTTP 429. The companion groups above use its sanitized response categories. Of 21 HTTP 200 responses, one omitted the expected training-only remedy, one overstated Lasso's effect and one refused a supported housing cell. The companion had 18 passes and 71 failures under the stated rubric. The original harness also stopped at a deterministic table shortcut because it assumed every request invoked the generator. The replacement captured responses directly at the current HTTP boundary.

## Solutions Implemented

Exact-label evidence selection resolved the measured figure-selection deficit. The standalone calculator fallback recovered the W01 failure mode without calling Gemini for arithmetic. The post-fix suite and actual API retest verified both changes. The citation rejection, Lasso phrasing, grading omission and supported housing-row refusal remain open. The run supplies no evidence that either can be resolved by changing retrieval scores.

## Known Limitations and Unresolved Issues

Live end-to-end verification is incomplete in the sense that many prompts could not produce a valid answer during the provider-limited window. The audit attempted all 89 and retained each outcome. Local table verification covers two actual answers per table and seven retrieval probes per table. Live factual and comparative generation across all table rows remains unverified. The expanded 36-probe figure benchmark and local asset checks do not establish live answer accuracy for all 18 figures. There is no independent fresh question set spanning all chapters beyond the reused corpus probes and added figure-number prompts. Four unprinted figure details remain documented. Deployment readiness remains blocked by live answer reliability and remaining answer-quality failures.

Security checks returned no configured credential matches in 65 frontend build files. Invalid visual lookups returned 404 or 422, the environment and PEM ignore rules are present, and `pip check` found no broken requirements. This workspace has no Git metadata for commit-history review. No production or remote Git security review occurred.

## Reproduction Commands

From backend, run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`. Set `NIDUS_LIVE_HISTORY=1` and `RUN_GEMINI_LIVE=1` and target `tests/test_history_aiven.py tests/test_gemini_live.py` for the opt-in checks. Run `./.venv/Scripts/python.exe -B audits/phase5/audit_corrections_v2.py evaluation/new_content_check.json` and use `evaluation.phase13_qa integrity` with a fresh destination for index verification. From frontend, use `npm run build` and Playwright with `NIDUS_REAL_BACKEND=1` and `NIDUS_REAL_VISUALS=1` against a running companion backend. Each saved live row contains the original JSON question and exact response for replay or investigation.

## Dependencies on Previous and Next Phases

The final post-fix integration compared 252 protected hashes before and after. The original PDF and approved corpus stayed intact. New audit outputs were written to fresh paths. An earlier all-bank hash guard observed concurrent audit and code writes in its broad tracked set. The row-level evidence survived and the isolated post-fix integrity check completed successfully.

## Current Approval Status

Phase 13 awaits explicit user approval. Deployment remains pending.

## Post-Audit Remediation Supplement (10 December 2026)

Following the authoritative Antigravity live audit ([ANTIGRAVITY_FINAL_LIVE_TEST_REPORT.md](ANTIGRAVITY_FINAL_LIVE_TEST_REPORT.md), 41/89 live passes and 41/46 pre-quota passes vs. 18/89 previously), all six identified defects plus the `TB03`/`P07` improvements were remediated across three logical commits (`6195819`, `453af38`, `e619c87`) without weakening citation validation or altering the corpus/index:

- **Offline backend `pytest`:** **172 passed, 11 skipped, 0 failed** (`60.54 s`, `+14` new regression tests).
- **Frontend production build & Playwright Chromium:** Build passed (`10.54 s`); **16 / 16** real-backend Playwright tests passed.
- **Live Aiven MySQL (`test_history_aiven.py`):** **6 / 6 passed** (`227.64 s`); existing Aiven row counts verified unchanged (`2` users, `1` conversation, `21` messages).
- **Local integration & integrity:** `T01` (`facets=1, p.8`), `P03` (`facets=1, p.16`), and `TB03` (`Table 3.5.1` anchored first on p.18) verified; `/ui/ask` now blocks **31/40** out-of-book questions locally with 0 Gemini calls under a 429 outage (up from 0/40); **252/252** protected file hashes unchanged.
- **Focused live probes:** `TB02` (`5.2 ms`), `W01` (`689 ms`), `P09` (`678 ms`), `O05` (`696 ms`), `ask-W01` (`484 ms`), and `ask-O05` (`463 ms`) all returned HTTP 200 with `0` Gemini calls; the 10 Gemini-dependent probes confirmed Google AI Studio Free Tier's 500 RPD quota remained exhausted and fast-failed cleanly in `201–1,164 ms` (down from ~35 s). Live Gemini re-grading of those 10 prompts awaits quota reset. See [ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md](ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md).
