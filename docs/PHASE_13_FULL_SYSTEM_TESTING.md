# Phase 13 — Full system testing and quality assurance

**Status** · QA completed, awaiting approval

## Phase Objective

Independently verify the approved application from evidence retrieval through browser rendering, without changing its behavior.

## Why This Phase Was Necessary

Ranking, answer correctness, source provenance, and visual evidence placement can fail at different points. Each needs its own check.

## Technologies and Libraries Used

pytest, FastAPI TestClient, Playwright Chromium, MiniLM, ChromaDB, Gemini, PyMuPDF and SHA-256.

## Technical Explanation of How It Works

A retrieval hit is the first ranked child whose resolved parent equals the designated book record. Recall and MRR use only the 42 answerable questions and the full 177-child ranking. The Phase 8 overlap uses the same 30 answerable cases as its historical benchmark. Retrieval relevance does not measure whether the generated answer is correct.

## Architecture and Data Flow

Browser → FastAPI → verified local index and complete parent → evidence gate → Decimal calculator or Gemini → verified citations → PDF.js. Local tests run against disposable copies of ChromaDB.

## Implementation Details

Added a diagnostics harness and a browser test for the original PDF checksum and repeated-quote fallback. Reviewed successful live answers against the questions and expected results. Tested the assessment and UI endpoints separately. No application source was changed.

## Important Configuration and Parameters

Active corpus is transcription-v2. The default serving configuration uses a 12-candidate reranker. Live runs used the existing local Gemini settings, with no automatic retry added. The focused live sample is diagnostic and is not an independent holdout.

## Input and Output Files

- Existing Phase 8 through 8.2 datasets supply 78 cases, including 42 answerable cases.
- [Initial 20-question system sample](../backend/evaluation/phase13_live.json), [four follow-up cases](../backend/evaluation/phase13_live_retest.json), and [provider retry](../backend/evaluation/phase13_live_ridge_retry.json) record the actual questions, expected answers where applicable, responses, citations and timings.
- [Four supported arithmetic probes](../backend/evaluation/phase13_calculations.json) cover two house-price inputs and both directions of the ROC AUC difference. Combined with the text, table, figure, and unsupported groups below, these provide at least four cases in each required category.
- The assessment sample includes T01/T02/T04/T06 (text), TB01/TB02/TB04/TB06 (tables), F01/F02/F04/F05 (figures), W01/P09/W03/W04 (numerical and worked examples), and O05/O08/H01/J02 (unsupported). W01/P09 exercise Python, W03/W04 ask for book-reported values. A separate Bayes arithmetic probe tested a third calculation intent outside the two supported handlers.
- [Retrieval](../backend/evaluation/phase13_retrieval.json) and [integrity](../backend/evaluation/phase13_integrity.json) record independent results. Historical reports were preserved.

## Actual Results and Statistics

| Scope and strategy | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| 42 answerable, hybrid | 78.57% | 85.71% | 90.48% | 0.8323 |
| 42 answerable, reranked | 83.33% | 100% | 100% | 0.9127 |
| Phase 8 overlap, hybrid | 86.67% | 93.33% | 96.67% | 0.9032 |
| Phase 8 overlap, reranked | 90% | 100% | 100% | 0.9500 |

The hybrid overlap reproduced historical Phase 8 performance. The reranker found the four paraphrase targets that hybrid missed in the top five. Repeated MiniLM encoding produced bitwise-equal query vectors in the consistency probe.

Initial system sample returned **14/16** supported answers. Manual review found the core requested answer correct in those 14. T02 explained leakage but omitted the training-only remedy listed in the expected answer. All **4/4** unsupported questions were blocked before Gemini. The 14 successful responses contained **15 verified citations** and **20 verified supporting quotes**. One response used multiple sources. The two local arithmetic results were **$179,500** and **0.09 AUC units**, with substitutions, units and citations. The additional house-price case reproduced $220,000 and the reverse ROC difference was -0.09. All four arithmetic cases returned the expected viewer page. The unsupported Bayes request refused.

## Testing Methodology and Actual Test Results

- **Unit and mocked/local backend integration:** combined offline pytest run 109 passed, zero failures, four live opt-ins skipped, in 55.58 s. The test suite includes input and failure paths, citation validation and calculator precision.
- **Browser:** 8 passed in 20.6 s, using controlled sources for highlighting and one real local calculator flow. The original PDF hash matched, repeated literal text produced no misleading mark, and the previous controls, alignment and mobile cases passed. Phase 12 contains the separate all-48-pages audit.
- **Live Gemini:** 14 inference calls in the initial 20-case run. No transport error on that run, with two answer validation failures. Follow-ups had one HTTP 503, which recovered on retry, and one persistent citation failure. The first-pass counts above exclude retries.
- **Security:** no CORS allowance observed for the tested external origin. The direct Vite filesystem request for the environment file returned 403. Unrecognized reference paths returned the SPA HTML, without PDF or credential content. Environment files are ignored. Git history could not be inspected because this workspace has no Git metadata. npm audit reported four low-severity entries in the transitive KaTeX chain and no moderate or higher entries. Python pip check found no broken requirements. A Python advisory scan and remote repository review were not performed.
- **Performance:** Uvicorn startup 8.83 s, warm house-price request 514.75 ms, embedding 28.61 ms, retrieval 499.64 ms including 454.26 ms reranking, calculator 0.45 ms. Phase 12's comparable single request took 728.90 ms. These single samples do not establish a speed improvement. Across full-ranking retrieval probes, median hybrid and reranked times were 31.45 and 693.83 ms. Initial Gemini median was 1.55 s across 14 calls. Browser landing was 314 ms and citation-to-canvas was 913 ms in one run. TestClient process working set was 527.86 MiB, and canonical Chroma storage was 2.94 MiB.

## Problems Encountered

| Case | Expected | Observed and cause | Proposed action and retest |
|---|---|---|---|
| F05 contour plots | Smaller step smooth, larger step zigzags | HTTP 502, citation rejected by source ID/quote verification. The sanitized result does not identify the specific failed subcheck. | Inspect a redacted structured draft in a separate diagnostic run. Retest reproduced the rejection. |
| W03 Softmax | Cat, about 66% | Initial answer blocked because the required approximation qualifier was absent. | Retain the guard. Retest correctly returned cat with about 66%. |
| TB03 Ridge/Lasso | Distinguish exact-zero behavior | Provider HTTP 503 surfaced as gateway failure. | Retest once after the transient provider error. Retry returned the correct distinction. |

See the [supplementary RAG audit](PHASE_13_SUPPLEMENTARY_RAG_AUDIT.md) for the reproduced Greek-character quote mismatch, multi-parent probes and disposable install results.

## Solutions Implemented

Added only test coverage and audit reporting. The original QA run did not apply fixes. The authorized changes and retests follow.

### Authorized adaptive RAG improvements

The assessment API, original PDF, calculator, index and stable corpus IDs are unchanged. The generator keeps the original question and uses bounded facet queries derived from approved terminology and explicit request boundaries. Searches resolve to complete parents and preserve child witnesses in the evidence plan. The existing gate still evaluates unsupported requested details. Each facet must qualify before generation, and a numbered-facet response must cite a selected parent for each facet. Exact definition matches narrow context to the authoritative parent. For multi-part requests at most two distinct parents per facet are selected, and parent IDs are deduplicated across facets.

The server assigns excerpt IDs from parent ID and source offsets. Gemini selects excerpt and source IDs, and the server reconstructs the quote using the original substring and applies the existing strict citation and numerical checks. The implementation does not fold Greek symbol case. Provider generation retries HTTP 503 and retryable 429 with at most three attempts and 0.5 s and 1 s backoffs. Permanent failures and identified daily or zero-quota limits are surfaced without further attempts. No provider messages are exposed.

The final offline backend suite passed **124 tests**, with four live opt-ins skipped, in 54.96 seconds. The separate browser integration passed its real FastAPI calculator case. Mocked provider tests verified bounded 503/429 backoff, permanent error handling and exact Greek-symbol and excerpt-ID checks.

On the unchanged 42-question ranking benchmark, before and after metrics matched. Hybrid Recall@1/3/5 was 78.57% / 85.71% / 90.48% (MRR 0.832317). Reranked recall was 83.33% / 100% / 100% (MRR 0.912698). Gains on the supplementary sample were in evidence coverage. All three previously audited joint questions had the required parent coverage and answered live, up from one of three. The three-concept definition returned three source pages (5, 16 and 17). The four critical exact-detail requests were blocked before generation. Both arithmetic routes answered in the offline diagnostic and the running browser verified the house-price flow with the exact assessment payload.

The recorded live sweep answered 10 of 13 answerable questions on the first pass. All 20 emitted citations and 21 quotes verified against the corpus. The 13 inference calls had a median provider-path time of 3.05 s. Four ML definition probes answered, with the abbreviation interpretation stated conditionally. Machine language was blocked locally. The contour request returned provider 504 in the sweep and subsequently answered with the exact lowercase Greek symbol in the server-owned quote. The combined gradient question received 504 again on retry. Softmax initially failed facet-to-source validation because the isolated second part lost the class scores and referred to an unspecified “it”. Dependent facets now inherit the preceding request's subject and numeric context. The final Softmax retry sent only page 22 and returned cat with about 66% in 1.78 s.

All 234 original files are accounted for. 233 hashes are unchanged and the only approved change among the originals is `backend/app/answer_generator.py`. No corpus artifacts changed.

- [Offline metrics and evidence](../backend/evaluation/phase13_adaptive_verified_offline.json)
- [Live sweep](../backend/evaluation/phase13_adaptive_verified_live.json)
- [Contour retry](../backend/evaluation/phase13_adaptive_f05_retry.json)
- [Gradient retry](../backend/evaluation/phase13_adaptive_gradient_retry.json)
- [Softmax retry](../backend/evaluation/phase13_adaptive_softmax_retry.json)

The rule-based planner is bounded to five facets and does not establish semantic entailment by itself. Ambiguous aliases may still require a conservative interpretation or abstention. Retrieval score and parent coverage are separate from whether a claim answers a facet. Broader paraphrase, adversarial and provider reliability testing remains useful.

The managed Windows clean environment installed with `-c constraints-windows.txt` (`regex==2026.12.6`). Pip check passed, and health plus all 28 calculator tests passed. The earlier unconstrained install blocked the newer native extension. The working environment and Windows security controls were preserved.

From backend, run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`. To reproduce the data diagnostics, invoke `./.venv/Scripts/python.exe -B -m evaluation.phase13_adaptive_audit evaluation/phase13_adaptive_new.json`. Set `NIDUS_ADAPTIVE_LIVE=1` for live tests and optionally pass repeated `--case ID` flags. The artifact writer refuses to replace an existing report.


## Known Limitations and Unresolved Issues

The question set covers both supported calculator handlers and sourced numerical examples. General textbook calculations are outside the current arithmetic coverage. Live Gemini wording and availability can vary. A correct source match does not independently prove entailment, and diagram descriptions may lack a literal PDF highlight. Submission readiness is unverified pending a clean installation, remote repository access and safety review, the demo recording and a decision on the persistent F05 failure.

## Reproduction Commands

From backend, run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`. Run `./.venv/Scripts/python.exe -B -m evaluation.phase13_qa retrieval evaluation/phase13_new_retrieval.json` or use `integrity` with a fresh output path. For live use `live` followed by a fresh output path and repeat `--case ID`. Start `uvicorn ui_api:app` and run `npm test` from frontend with `$env:NIDUS_REAL_BACKEND='1'` to include the real browser workflow. Use `npm audit` for frontend advisories and `python -m pip check` for installed Python requirements consistency.

## Dependencies on Previous and Next Phases

Reuses the approved Phase 12 application and corpus. Before and after index audits resolved all 177 parent links and verified all 177 exact original 384-dimensional vectors, documents and metadata. All 234 protected file hashes stayed stable. No rebuild or embedding regeneration occurred.

### Local runtime follow-up

The user-reported Equation 2.3.1 prompt reproduced evidence insufficiency: formula and figure evidence omitted the learning-rate prose. Supplying that prose let the system verify the complete source set, although one provider draft still failed citation validation. Explicit equation-and-role requests of this form now have a narrowly scoped extractive path when both verified passages are present. The exact prompt returned HTTP 200 with two page 13 citations in the real local pipeline. Gemini gateway timeouts can now use the same bounded retry policy. The reader reserves scrollbar space and avoids redundant text-readiness updates and callback changes. The frontend distinguishes provider unavailability from citation verification errors.

### Book-grounded UI follow-ups

The companion UI endpoint now exposes verified passages and optional related topics and suggested questions. Each suggestion points to an existing verified citation. Definitions and headings in cited parent records supply candidate terminology. A comparative suggestion requires explicit contrast in one cited passage. Topics immediately send a new question, while suggested questions populate the composer. Unsupported answers omit the sections. The exact assessment response remains `answer` and `sources`.

The UI separates the source passages under “From the Book” from the existing grounded answer under “Explained by NidusLab.” This reuses the verified response rather than making an additional generation call. Calculations retain their existing display. PDF navigation and highlighting still use the original evidence arrays.

UI spelling recovery offers Gemini a bounded set of corpus-based spellings while retaining the original question. Python rejects any selection outside that set and reruns the normal local evidence checks for accepted variants. Short or ambiguous phrases can still be refused. This is conservative spelling recovery, with no guarantee of interpreting all paraphrases or abbreviations. Follow-ups are deterministic and appear only when cited records supply suitable terminology.

The offline backend suite reported 128 passed and four live opt-ins skipped. After refining two-word spelling recovery, the focused backend suite passed 19 tests. TypeScript and the Vite build passed. Three focused browser checks verified the follow-up workflow, the original PDF checksum and ambiguous-quote handling, and a stable idle PDF canvas. Live checks returned a grounded answer and follow-up for “wht is ml,” answered the overfitting definition, preserved an empty source list for machine language, and preserved the exact assessment payload on the house-price calculation.

Of the 234 baseline files, only the two authorized application adapters, `backend/app/answer_generator.py` and `backend/app/main.py`, changed. The original PDF, verified source artifacts, and historical outputs retained their hashes.

### Short-form normalization follow-up

The chat now asks Gemini to approve a bounded, corpus-derived normalization before retrieval. For bare `ml`, live Gemini selected `What is machine learning (ML)?` and the UI API returned HTTP 200 with PDF page 5. Focused tests passed 23/23, including the Gemini-before-retrieval order and rejection of unlisted rewrites.

## Current Approval Status

Phase 12 remains approved. Phase 13 QA is completed and awaiting explicit approval. Deployment and Phase 14 remain pending.
