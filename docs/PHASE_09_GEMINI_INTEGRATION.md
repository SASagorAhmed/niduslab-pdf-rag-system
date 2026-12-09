# Phase 9 — Gemini integration

**Status** · Completed and approved

## Phase Objective

Generate grounded textbook answers with verified source IDs.

## Why This Phase Was Necessary

Retrieved relevance identifies candidate evidence. The application needs a separate answer layer that can reject unsupported requests and preserve source metadata.

## Technologies and Libraries Used

Official google-genai SDK, Pydantic, python-dotenv, existing local MiniLM and ChromaDB, and optional local cross-encoder.

## Technical Explanation of How It Works

The evidence gate selects complete parent records and can reject requests before a network call. Gemini emits structured claims, source IDs and supporting quotes. The backend checks each quote against the cited parent, checks claim numerals against the supporting quotes or question, and constructs all citation metadata locally.

## Architecture and Data Flow

Question → MiniLM → ChromaDB hybrid retrieval → optional 12-candidate rerank → evidence gate → approved parent records → Gemini → verified answer and citations.

## Implementation Details

`app/answer_generator.py` supplies the injectable generation component and sanitized provider errors. `app/gemini_evaluation.py` benchmarks all prior questions. The local evidence gate rejects unpublished Gaussian initialization means and covariance matrices.

## Important Configuration and Parameters

Read `GEMINI_API_KEY` and optional `GEMINI_MODEL` from backend/.env with process environment overrides. Default `gemini-3.5-flash-lite` verified with Gemini models.get and live generation. Requests use a structured JSON response and a 25-second SDK timeout.

## Input and Output Files

Active transcription-v2 parents feed the generator. See [full run](../backend/evaluation/gemini_report.json) and [critical rerun](../backend/evaluation/gemini_critical_rerun.json).

## Actual Results and Statistics

Final verification processed the original 78 questions. The first pass answered 17/42 in-book questions and refused all 36 unsupported questions locally. After paced and targeted retries, 40/42 in-book questions returned answers. Manual review found 39 fully correct and one with a wording qualification (P07, Lasso's ability to set some weights exactly to zero). W01 and P09 still require arithmetic. See the [first pass](../backend/evaluation/gemini_final_regression_78.json), [paced retries](../backend/evaluation/gemini_final_regression_retries.json), [targeted retries](../backend/evaluation/gemini_final_regression_targeted_retries.json), and [combined audit](../backend/evaluation/gemini_final_regression_audit.json).

In the qualification rerun, TB02, TB03 and W03 all passed manual review. The [before-and-after review](../backend/evaluation/gemini_qualification_review.json) records the exact questions, answers, citations and review reasoning. The original benchmark was retained.

Full run answered 34/42 in-book questions and refused 36/36 unsupported before calling Gemini. All 34 returned answers cited their designated source with verified citation metadata. A manual pass found 31 fully correct and three generally correct with qualification issues. Median API latency 1.64 seconds across 42 calls. The 14-case rerun answered 11/11 in-book cases and blocked 3/3 unsupported. Median API latency 1.23 seconds across its 11 calls.

## Testing Methodology and Actual Test Results

Final offline suite: 53 passed and one opt-in live smoke test skipped. The 18 mocked generator cases passed separately. Unknown IDs alone and alongside a valid ID were rejected with empty citations. The saved live responses were audited against the active corpus and PDF page labels. Across the final 40 answers, 38 were single-source and two were multi-source, with 43 verified citations and 52 verified supporting quotes. The four critical unsupported cases (O05, O08, H01, J02) stopped before calling Gemini. The Softmax answer initially failed closed on an unqualified approximation and then returned about 66% on retry.

Qualification regression: 18 mocked generator tests passed. The final 11-case live run passed all three qualification cases and blocked all four unsupported questions before Gemini. Two HTTP 503 errors and one rejected quote affected the other regression cases; all three answered with verified citations on a separate retry. See the [final run](../backend/evaluation/gemini_qualification_final.json) and [retry](../backend/evaluation/gemini_qualification_regression_retry.json).

The offline suite passed 47 tests with the live smoke test skipped by default. The 12 mocked generator tests passed. The separately enabled real Gemini smoke test passed. Corpus fingerprints were checked in both benchmarks.

## Problems Encountered

Final regression: the initial 42 inference calls recorded 24 HTTP 429 errors and one missing-approximation refusal. The 25 paced retries returned 18 answers, three HTTP 503 errors, one rejected citation, one unsupported number and two insufficient responses. A final five-case retry recovered all five provider or validation failures. Median API time was 0.167 s for the initial batch (including fast quota errors), 1.401 s for the paced retries and 1.524 s for the targeted retries. Median API time for answered calls across runs was 1.407 s. The quota probe succeeded and is excluded from benchmark timing.

The first live run recorded four HTTP 503 errors and one HTTP 504 error. One quote failed validation and a derived numeral was rejected. The house-price calculation was refused because generation does not execute the calculator.

## Solutions Implemented

The qualification pass asks Gemini to distinguish table entries from prose tendencies, express Lasso as a capability, and copy short verbatim support. The backend checks whether percentages marked approximate in the full cited parent remain approximate in the answer, even if the model crops its quote. Canonical whitespace is sent without changing the evidence content.

The targeted rerun recovered all five initial provider failures and the failed quote case. Grounding uses model-generated quotes, validated source IDs, and local metadata. Exact unsupported requests for salaries, raw coordinates and Gaussian initialization values were blocked before generation.

## Known Limitations and Unresolved Issues

Final verification leaves two arithmetic questions (W01 and P09) unanswered and one table-based Lasso answer (P07) with wording that could state the capability more explicitly. These results are specific to this dataset and run.

A genuine quote can still be paired with an imprecise paraphrase. Automated checks do not establish semantic entailment, unit equivalence or general out-of-book reliability. The original Ridge/Lasso and Softmax qualification issues passed the targeted follow-up. Provider errors and nonverbatim quotes can still cause refusals. The targeted qualification rerun passed manual review. Approximation validation covers explicitly qualified percentage expressions in the cited parent. It does not establish complete semantic entailment. Computed results remain Phase 10 work.

## Reproduction Commands

From backend, run `./.venv/Scripts/python.exe -B -m pytest -q` for offline tests. Set `RUN_GEMINI_LIVE=1` to enable the live test. Run `./.venv/Scripts/python.exe -B -m app.gemini_evaluation --output evaluation/new_run.json` to preserve the saved benchmark.

## Dependencies on Previous and Next Phases

Depends on approved Phase 8.2. Phase 10 will add deterministic math. Phase 11 will integrate the final question endpoint.

## Current Approval Status

Implemented, evaluated and explicitly approved.
