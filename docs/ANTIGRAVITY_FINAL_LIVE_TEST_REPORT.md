# NidusLab — Antigravity Final Comprehensive Live Test Report

**Audit Date:** 10 December 2026 (Asia/Dhaka)  
**Repository:** `https://github.com/SASagorAhmed/niduslab-pdf-rag-system.git` (`master` @ `fc50578`)  
**Scope:** Strictly read-only, non-destructive end-to-end verification of the existing unmodified NidusLab application. **Zero application files modified. Zero Aiven records deleted. All 252 protected corpus/application hashes unchanged before and after testing.**

---

## Executive Summary (Separated by Execution Mode)

| Verification Layer | Result | Scope & Notes |
|---|---|---|
| **1. Mocked / Offline Backend (`pytest`)** | **158 passed, 11 skipped, 0 failed** (`50.44s`) | Full unit, retrieval, evidence gate, calculator, citation, API contract, visuals, intent, and scenario regression suites (offline HuggingFace mode). |
| **2. Local Integration (Zero Gemini Calls)** | **Visuals 33/33 · Tables 30/30 · Calculations 17/17 · Local OOB Gate 38/40** | Real FastAPI lifespan, copied ChromaDB, MiniLM, 12-candidate cross-encoder, `/ui/book-visual`, deterministic `Decimal` calculator & `scenario_reasoning`, exact table lookups under simulated 429 outage, and `POST /ask` local evidence gate. |
| **3. Frontend Build & Real-Backend Playwright** | **Vite build PASS · 16/16 Playwright PASS** | TypeScript + Vite production build (`10.72s`); all 9 Chromium Playwright specs against live local `ui_api:app` (all 15 tables, figures, DOM highlighting, history/exports, clarification reload, original PDF SHA-256, real FastAPI calculation). |
| **4. Live Aiven MySQL Integration** | **6/6 passed** (`232.61s`) | TLSv1.3, MySQL 8.4.13, UTC session, 5 InnoDB tables, ownership/search/rename/delete/clear/export, calculator & clarification reload, 5-turn context persistence. Existing Aiven rows verified 100% untouched (`2` users, `1` chat, `21` messages). |
| **5. Live Gemini 89-Question Bank (Sequential, 3–5 s pacing)** | **41/89 PASS (41/46 = 89.1% pre-quota-cap)** | **33/38** supported + **8/8** unsupported passed cleanly before Google AI Studio Free Tier **500 RPD daily quota** exhausted at Q46 (`P08`). **5 real application defects** exposed (`T01`, `T02`, `T06`, `TB07`, `P03`); **43** remaining requests hit `HTTP 429` RPD quota (surfaced as HTTP 502). **100% citation validity (36/36 emitted citations across 34 answered responses).** |

---

## Pre-Test Inspection Results

- **Git state:** Branch `master` at commit `fc50578` (synced cleanly with `origin/master`). No application code changed.
- **Reference PDF:** `backend/data/Machine_Learning_Essentials.pdf` SHA-256 verified (`0ad5b52fa4b2788ce6e1d288882eab3b000ba5b307be7e7d0881de3834ab954e` — exact match).
- **Active corpus (`transcription-v2`):** `162` complete parent records, `177` searchable segments.
- **ChromaDB integrity (disposable copy, before & after):** `177/177` unique records, `177/177` exact original 384d vectors, `177/177` exact documents & metadata, `177/177` valid parent links, max cosine component delta `1.49e-8` (within `1e-7` tolerance), **`252/252` protected file hashes unchanged**.
- **Gemini configuration:** Key present in `backend/.env` (never printed); model `gemini-3.5-flash-lite` verified via `models.get` (`1,401.6 ms` pre-test, `399.9 ms` mid-test).
- **Aiven MySQL connectivity:** Connected over `TLSv1.3` (`3,232.9 ms`), schema `defaultdb`, MySQL `8.4.13`, session timezone `+00:00`. Pre-test and post-test row counts matched identically: `anonymous_users: 2`, `conversations: 1`, `messages: 21`, `message_sources: 3`, `message_figures: 2`.

---

## 1. Total Questions Tested (Live 89-Question Bank)

- **Total questions attempted sequentially on `/ui/ask`:** **89** (78 frozen Phase 8–8.2 benchmark cases + 11 figure capability probes, identical to `backend/evaluation/final_question_bank_graded.json`).
- **Pacing & retry harness:** Sequential execution, `3–5 s` random pause between questions, `120 s` client timeout, up to `3` retries with jittered exponential backoff (`4s × 2^attempt + U(0.5, 2.0)`) on retryable provider failures only. Citation failures and ordinary book-not-found responses were **never retried**.
- **Executed before Gemini Free Tier 500 RPD quota exhausted (Q01–Q45 + Q47 local calculator fallback):** **46**
- **Blocked by Gemini Free Tier 500 RPD daily limit (Q46, Q48–Q89):** **43**

## 2. Successful Answers

- **Total live PASS (89-question bank):** **41 / 89** (**46.1%** overall; **41 / 46 = 89.1%** of non-429-blocked requests).
  - **Supported answers passed:** **33 / 38** executed supported questions (**86.8%**), including **all 4 mandatory Mr. X assessment questions** (`TB01` p. 47, `TB02` p. 18, `F01` p. 33, `W01` p. 16), **`P09`** (`0.09 AUC units`, p. 27), **all 7/7** attempted figure questions (`F01`–`F07`), and **all 10/10** formula & worked-example questions (`M01`–`M05`, `W01`–`W05`).
  - **Note on `TB03`:** Answered accurately and preserved both qualifications (Ridge *"rarely"*, Lasso *"tends to"*) citing PDF pages 17 and 18 prose (`text`), though `Table 3.5.1` was not co-cited.
  - **Note on `P07`:** Unlike Codex's run, `P07` **passed** in this run by explicitly attributing the entry to the comparison table (*"In the comparison table, the lasso penalty (sum of absolute values) is listed as setting weights exactly to zero, whereas ridge regression (sum of squares) does not."*), citing `Table 3.5.1` (p. 18).

## 3. Failed Answers

- **Total live FAIL (89-question bank):** **48 / 89**
  - **5 Application / Answer-Quality Failures** (all occurred before the RPD quota cap):
    1. `T01` — `HTTP 502` (`citation_validation_failure`)
    2. `T02` — `HTTP 200` (explains data leakage & optimistic bias, but omits fitting scaling on training split only)
    3. `T06` — `HTTP 502` (`citation_validation_failure`)
    4. `TB07` — `HTTP 200` (false refusal `insufficient=true` on supported `Table 1.2.1` House 5 price `268`)
    5. `P03` — `HTTP 502` (`citation_validation_failure`)
  - **43 Provider Quota Failures** (`HTTP 429 RESOURCE_EXHAUSTED`, Free Tier 500 RPD cap → surfaced by `/ui/ask` as `HTTP 502`).

## 4. Unsupported Questions Correctly Rejected

- **Live `/ui/ask` (before RPD cap):** **8 / 8 (100%)** — `O01` through `O08` all returned `HTTP 200`, `insufficient: true`, `sources: []`, zero hallucination, zero general-knowledge leakage.
- **Local `POST /ask` evidence-gate verification (all 40 unsupported cases in the 89 bank: `O01`–`O08`, `N01`–`N12`, `H01`–`H12`, `J01`–`J04`, `fig-STOP`, `fig-BIAS`, `fig-ACTEXACT`, `fig-PCAEXACT`):**
  - **38 / 40 (95.0%) blocked locally with ZERO Gemini calls** (returning exact `UNKNOWN` and `sources: []`).
  - Only `fig-BIAS` (unlabelled sweet-spot complexity) and `fig-PCAEXACT` (unprinted individual PCA bar values) proceed to Gemini where `manual_review` flags enforce abstention.
  - **Critical finding:** 30 of the 43 `HTTP 429` failures on `/ui/ask` (`N01`–`N12`, `H01`–`H12`, `J01`–`J04`, `fig-STOP`, `fig-ACTEXACT`) are locally-blockable unsupported questions that failed **solely** because `/ui/ask` calls `decide_intent()` *before* local evidence gating.

## 5. Provider Errors (Distinguished by Exact Category)

| Error Category | Count (89 Bank) | Root Cause Observed |
|---|---:|---|
| **HTTP 429 (`RESOURCE_EXHAUSTED`, Free Tier RPD = 500)** | **43** | Verified directly via Gemini SDK probe: `generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 500, model: gemini-3.5-flash-lite, description: Generate content requests per day limit exceeded on Free Tier.` Surfaced to HTTP client as `HTTP 502` (`"The conversation provider could not determine how to respond."`). |
| **Citation Validation Failure (`HTTP 502`)** | **3** | `T01`, `T06`, `P03` — surfaced as `HTTP 502` (`"The answer could not be verified."`). Never classified as provider outage or missing book info. |
| **HTTP 500 / 503 / 504** | **0** | None observed during paced sequential execution. |
| **Invalid JSON** | **0** | None observed at HTTP boundary. |

## 6. Timeout Cases

- **Client-side 120 s request timeouts:** **0**
- **Backend SDK 12 s timeouts (`open_gemini` `timeout=12000`):** **0** observed in this run (longest single successful Gemini turn was `16,875.53 ms` total across 2 sequential calls: intent + answer, each staying below 12 s individually).

## 7. Retry Statistics

- **Questions requiring retries:** **43 / 89** (100% of retried cases were the 43 post-quota `HTTP 429` RPD failures; **0 retries** were needed on Q01–Q45 and Q47!).
- **Total retry attempts executed:** **129** (3 retries × 43 quota-exhausted requests).
- **Retry wait duration (for 429 cases):** Mean `31,798.81 ms`, Median `31,874.15 ms`, P95 `33,104.79 ms`.
- **Retries on citation failures or book-not-found:** **0** (strictly respected non-retryable policy).
- **Code defect confirmed during retry analysis:** `GeminiClient.generate()` checks `("perday", "per_day", "limit: 0", "limit': 0")` in `answer_generator.py:240`, which **misses `"per day"` (with a space)** in Google's actual message (`"requests per day limit exceeded"`), and `GeminiClient.decide_intent()` (`answer_generator.py:190-203`) has **no daily-quota fast-fail check at all**.

---

## 8. Table Results (15 / 15 Verified Locally & in Browser; 6 Live Tables Covered Pre-Cap)

- **Local `/ui/book-visual` verification:** **15 / 15 tables** returned HTTP 200 with exact caption, complete structured headers/rows (including `Table 5.3.1` confusion-matrix axes `Predicted`/`Actual`), and valid PNG crops.
- **Local exact cell lookup verification (simulated 429 outage):** **30 / 30 exact cell questions** (2 per table across all 15 tables) answered accurately with exact table label and viewer page.
- **Browser verification (`table-inventory.spec.ts`):** **15 / 15 tables** rendered every heading/cell/axis in Chromium and navigated to the exact PDF viewer page (`8.9 s`).
- **Live Gemini bank table questions (pre-RPD cap):** **7 / 8 passed** (`TB01`, `TB02`, `TB03*`, `TB04`, `TB05`, `TB06`, `P06`, `P07` = 8 passes; `TB07` failed with false refusal on `Table 1.2.1`; `P08` hit RPD 429).

| Table | Section | PDF / Printed | `/ui/book-visual` Meta + Table + PNG | Exact Cell Lookups (Local) | Live Bank Questions Covered |
|---|---|---:|---|---|---|
| Table 1.2.1 | 1.2 Data, Features and Targets | 6 / 2 | PASS (200, structured + PNG) | 2/2 PASS | `TB07` (FAIL: false refusal), `P08` (429 RPD) |
| Table 1.3.1 | 1.3 Types of Learning | 7 / 3 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 2.3.1 | 2.3 Optimisation | 13 / 9 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 3.5.1 | 3.5 Regularisation | 18 / 14 | PASS (200, structured + PNG) | 2/2 PASS | `TB02` (PASS), `TB03` (PASS* prose), `P07` (PASS) |
| Table 4.4.1 | 4.4 Generative and Discriminative Approaches | 22 / 18 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 5.3.1 | 5.3 Measuring Classification Performance | 25 / 21 | PASS (200, structured + PNG) | 2/2 PASS | `TB05` (PASS) |
| Table 5.3.2 | 5.3 Measuring Classification Performance | 26 / 22 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 5.5.1 | 5.5 Diagnosing Problems | 28 / 24 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 6.1.1 | 6.1 k-Nearest Neighbours | 30 / 26 | PASS (200, structured + PNG) | 2/2 PASS | `TB06` (PASS) |
| Table 6.2.1 | 6.2 Naïve Bayes | 31 / 27 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 7.2.1 | 7.2 Ensemble Methods | 35 / 31 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 7.3.1 | 7.3 Support Vector Machines | 36 / 32 | PASS (200, structured + PNG) | 2/2 PASS | `TB04` (PASS) |
| Table 8.2.1 | 8.2 Activation Functions | 40 / 36 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table 9.3.1 | 9.3 Dimensionality Reduction | 46 / 42 | PASS (200, structured + PNG) | 2/2 PASS | Local + Browser verified (RPD cap blocked extra live probes) |
| Table A.1.1 | A.1 Algorithm Selection Guide | 47 / 43 | PASS (200, structured + PNG) | 2/2 PASS | `TB01` (PASS), `P06` (PASS) |

---

## 9. Figure Results (18 / 18 Verified Locally; 7 / 7 Live Pre-Cap Figures Passed)

- **Local `/ui/book-visual` verification:** **18 / 18 figures** returned HTTP 200 with verified captions and distinct valid PNG crops (`11.7 KB`–`152.7 KB`).
- **Browser verification (`book-visuals.spec.ts`):** Both same-page figures on p. 27 (`Figure 5.3.1` & `Figure 5.5.1`), mobile viewport fitting, missing-asset fallback, and exact viewer-page navigation passed (`5.0 s`).
- **Live Gemini bank figure questions (pre-RPD cap):** **8 / 8 passed (100%)** — `F01` (p. 33), `F02` (p. 27), `F03` (p. 8), `F04` (p. 39), `F05` (p. 13), `F06` (p. 16), `F07` (p. 34), `P09` (p. 27), plus `M04` co-citing `Figure 4.1.1` (p. 21). Zero unlabelled numerical values invented. Remaining `fig-*` probes (`Q79`–`Q89`) hit the Free Tier 500 RPD quota before reaching Gemini.

| Figure | Section | PDF / Printed | `/ui/book-visual` Meta + PNG | Live Bank Questions Covered |
|---|---|---:|---|---|
| Figure 1.5.1 | 1.5 The Machine Learning Workflow | 8 / 4 | PASS (200, 18,242 B PNG) | `F03` (PASS, p.8) |
| Figure 2.2.1 | 2.2 Probability and Uncertainty | 12 / 8 | PASS (200, 31,017 B PNG) | Local PNG + caption verified (RPD cap blocked extra live probes) |
| Figure 2.3.1 | 2.3 Optimisation | 13 / 9 | PASS (200, 63,838 B PNG) | `F05` (PASS, p.13), `fig-CONTOUR` (429 RPD) |
| Figure 3.2.1 | 3.2 Fitting by Least Squares | 16 / 12 | PASS (200, 17,379 B PNG) | `F06` (PASS, p.16), `P10` (429 RPD) |
| Figure 3.3.1 | 3.3 Flexibility, Underfitting and Overfitting | 17 / 13 | PASS (200, 21,240 B PNG) | `fig-COMPARE` (429 RPD) |
| Figure 3.4.1 | 3.4 The Bias–Variance Trade-off | 18 / 14 | PASS (200, 20,381 B PNG) | `fig-BIAS` (429 RPD; manual_review preserved) |
| Figure 4.1.1 | 4.1 Logistic Regression | 21 / 17 | PASS (200, 40,068 B PNG) | `M04` (PASS, co-cited p.21) |
| Figure 5.2.1 | 5.2 Cross-Validation | 25 / 21 | PASS (200, 14,552 B PNG) | Local PNG + caption verified (RPD cap blocked extra live probes) |
| Figure 5.3.1 | 5.3 Measuring Classification Performance | 27 / 23 | PASS (200, 18,132 B PNG) | `F02` (PASS, p.27), `P09` (PASS, 0.09 AUC, p.27), `fig-ROC`/`fig-AXES` (429 RPD) |
| Figure 5.5.1 | 5.5 Diagnosing Problems | 27 / 23 | PASS (200, 14,804 B PNG) | `fig-STOP` (blocked locally on `/ask`; 429 RPD on `/ui/ask`) |
| Figure 6.1.1 | 6.1 k-Nearest Neighbours | 29 / 25 | PASS (200, 33,930 B PNG) | `fig-COMPARE` (429 RPD) |
| Figure 7.1.1 | 7.1 Decision Trees | 33 / 29 | PASS (200, 13,005 B PNG) | `F01` (PASS, Reject, p.33), `fig-LOAN` (429 RPD) |
| Figure 7.1.2 | 7.1 Decision Trees | 34 / 30 | PASS (200, 20,011 B PNG) | `F07` (PASS, p.34) |
| Figure 7.3.1 | 7.3 Support Vector Machines | 36 / 32 | PASS (200, 37,070 B PNG) | Local PNG + caption verified (RPD cap blocked extra live probes) |
| Figure 8.1.1 | 8.1 From Neurons to Networks | 39 / 35 | PASS (200, 22,889 B PNG) | `F04` (PASS, p.39) |
| Figure 8.2.1 | 8.2 Activation Functions | 39 / 35 | PASS (200, 13,993 B PNG) | `fig-ACT` (429 RPD), `fig-ACTEXACT` (blocked locally on `/ask`; 429 RPD on `/ui/ask`) |
| Figure 9.1.1 | 9.1 Clustering | 43 / 39 | PASS (200, 34,181 B PNG) | Local PNG + caption verified (RPD cap blocked extra live probes) |
| Figure 9.3.1 | 9.3 Dimensionality Reduction | 45 / 41 | PASS (200, 28,514 B PNG) | `fig-PCA`/`fig-PCAEXACT` (429 RPD; manual_review preserved) |

---

## 10. Formula and Calculation Results

- **Live Gemini bank formulas & worked examples (`M01`–`M05`, `W01`–`W05`, `P09`):** **11 / 11 PASSED (100%)** with exact formulas, signs (`e^(−z)`), approximation qualifiers (`about 16%`, `about 66%`, `about 20`), and verified citations (`W01` `$179,500` p. 16; `P09` `0.09 AUC units` p. 27).
- **Local deterministic calculator & multi-turn scenario integration (`17 / 17 PASSED`):**

| Probe ID | Route / Handler | HTTP | Latency (ms) | Pages | Result Summary | Status |
|---|---|---:|---:|---|---|---|
| `ask-W01` | `/ask` | 200 | 563.70 | [16] | Formula: price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) Substitu… | PASS |
| `ask-house-book` | `/ask` | 200 | 455.41 | [16] | Formula: price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) Substitu… | PASS |
| `ask-P09` | `/ask` | 200 | 472.33 | [27] | Formula: AUC (k-NN) − AUC (logistic regression) Substitute: 0.95 − 0.86 Step 1: Subtract … | PASS |
| `ask-ROC-rev` | `/ask` | 200 | 556.41 | [27] | Formula: AUC (logistic regression) − AUC (k-NN) Substitute: 0.86 − 0.95 Step 1: Subtract … | PASS |
| `ask-house-missing` | `/ask` | 200 | 476.81 | [] | Provide an area in m² and an age in years. | PASS |
| `ask-house-badunit` | `/ask` | 200 | 469.62 | [] | Provide one area in m² and one age in years. | PASS |
| `ui-W01-fallback` | `/ui/ask` | 200 | 433.43 | [16] | Formula: price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) Substitu… | PASS |
| `ui-P09-fallback` | `/ui/ask` | 200 | 499.88 | [27] | Formula: AUC (k-NN) − AUC (logistic regression) Substitute: 0.95 − 0.86 Step 1: Subtract … | PASS |
| `ask-eq231-extractive` | `/ask` | 200 | 1727.25 | [13, 13] | Equation 2.3.1: new weights = old weights − learning rate × gradient. Definition 2.3.2 (G… | PASS |
| `scen-house-change1` | `scenario_reasoning` | 200 | 0.00 | [16] | Formula: price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) Substitu… | PASS |
| `scen-house-change2` | `scenario_reasoning` | 200 | 0.00 | [16] | Formula: price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) Substitu… | PASS |
| `scen-gd-scalar` | `scenario_reasoning` | 200 | 0.00 | [13] | Formula: new weights = old weights − learning rate × gradient Substitute: 2 − 0.2 × (3) S… | PASS |
| `scen-loan-reject1` | `scenario_reasoning` | 200 | 0.00 | [33] | Step 1: For your stated income condition above $40,000, the answer to ‘above $40,000?’ is… | PASS |
| `scen-loan-approve1` | `scenario_reasoning` | 200 | 0.00 | [33] | Step 1: For your income of $50000, the answer to ‘above $40,000?’ is yes. Step 2: With yo… | PASS |
| `scen-loan-boundary-approve` | `scenario_reasoning` | 200 | 0.00 | [33] | Step 1: For your income of $40000, the answer to ‘above $40,000?’ is no. Step 2: With you… | PASS |
| `scen-loan-reject2` | `scenario_reasoning` | 200 | 0.00 | [33] | Step 1: For your income of $30000, the answer to ‘above $40,000?’ is no. Step 2: With you… | PASS |
| `scen-loan-missing` | `scenario_reasoning` | 200 | 0.00 | [] | Could you provide the debt ratio? | PASS |

---

## 11. Citation Accuracy

- **Emitted citations across all 34 live answered responses (89 bank):** **36 / 36 citations (100%)** matched active `transcription-v2` parent metadata (`section`, 1-based viewer `page`, `type`, `label`) and passed independent verbatim supporting-quote verification against parent text.
- **Fabricated citations:** **0**
- **Unsupported answers with non-empty sources:** **0** (`8/8` live unsupported answers and `38/38` locally gated `/ask` answers returned `sources: []`).
- **Exact source/page match on all 4 Mr. X benchmark cases:** `TB01` → `Table A.1.1` (p. 47), `F01` → `Figure 7.1.1` (p. 33), `W01` → `3.2 Fitting by Least Squares` formula (p. 16), `TB02` → `Table 3.5.1` (p. 18).

---

## 12. Frontend Results (Build + Real-Backend Playwright)

- **TypeScript & Vite build (`npm.cmd run build`):** **PASSED** (`10.72 s`, 2,501 modules transformed; existing Vite `"use client"` & chunk-size warnings only).
- **Playwright Chromium Suite (`NIDUS_REAL_BACKEND=1`, `NIDUS_REAL_VISUALS=1`):** **16 / 16 PASSED** (note: Windows Playwright runner still hangs after printing `ok 16` due to Vite child process stdout handle — known Windows behavior):
  - `book-visuals.spec.ts` (2/2): original figure crops, structured table, mobile fallback, exact viewer page navigation.
  - `conversation-context.spec.ts` (1/1): clarification persists across browser reload before sending untouched reply.
  - `evidence.spec.ts` (2/2): exact DOM Range highlighting, same-page & cross-page switching, zoom alignment, mobile evidence.
  - `followups.spec.ts` (1/1): book sections, related topics, and suggested questions keep verified references.
  - `history.spec.ts` (1/1): saved chat rename, delete, clear-all, and PDF/TXT/JSON/clipboard/print exports preserve citations.
  - `phase13.spec.ts` (2/2): original PDF SHA-256 verification (`frontend_ms: 352 ms`, `citation_to_pdf_canvas_ms: 901 ms`), ambiguous quote fallback, idle canvas/text-layer stability.
  - `strict-book-intent.spec.ts` (1/1): casual & unsupported replies separated from verified book sections.
  - `table-inventory.spec.ts` (1/1): all **15/15** textbook tables verified cell-by-cell with exact PDF navigation (`8.9 s`).
  - `workspace.spec.ts` (5/5): desktop/mobile reader controls, unsupported/failed API error states, PDF load error visibility, and real FastAPI calculation (`$179,500`, p. 16).
  - **Streaming behavior:** Not implemented/enabled in the current codebase (standard request/response JSON).

---

## 13. Aiven Integration Results

- **Live Aiven integration suite (`NIDUS_LIVE_HISTORY=1 pytest tests/test_history_aiven.py`):** **6 / 6 PASSED** in `232.61 s`:
  - Schema (`5` InnoDB `utf8mb4` tables), foreign keys, UTC session, `TLSv1.3`, and reconnection verified.
  - Anonymous `__Host-nidus-device` cookie (`Secure`, `HttpOnly`, `SameSite=Strict`, `Cache-Control: no-store`), owner isolation, search, rename, delete, bulk clear, and PDF export verified.
  - Local calculator restoration (`$179,500`, p. 16), clarification & original question reload, 5-turn context window persistence, and changed-input multi-turn reasoning verified against live Aiven MySQL.
- **Data preservation check:** Pre-test and post-test read-only counts matched identically (`anonymous_users: 2, conversations: 1, messages: 21, message_sources: 3, message_figures: 2`). Zero existing Aiven rows deleted or modified.

---

## 14. Performance & Latency Measurements (Live 89-Question Bank)

| Metric | Sample `n` | Min (ms) | Mean (ms) | Median (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|
| **Total Request Duration (HTTP 200)** | 43 | 1,149.91 | **5,992.59** | 4,498.31 | **14,659.72** | 17,413.92 |
| **Total Request Duration (Non-429 Executed)** | 46 | 1,149.91 | 6,052.38 | 4,366.57 | 14,493.50 | 17,413.92 |
| **Total Request Duration (All 89 incl. 429 retries)** | 89 | 1,149.91 | 20,747.89 | 15,153.72 | 37,592.86 | 54,158.39 |
| **Local Retrieval + Cross-Encoder (HTTP 200, >0)** | 41 | 350.54 | **544.08** | 467.15 | **1,002.80** | 1,323.41 |
| **Total Gemini Latency (Intent + Answer, HTTP 200)** | 43 | 1,091.14 | **5,466.47** | 3,551.48 | **14,225.96** | 16,875.53 |
| — Intent Classification (`decide_intent`) | 43 | 756.85 | 2,399.98 | 1,326.86 | 7,608.22 | 10,569.83 |
| — Grounded Generation (`generate`, non-shortcut) | 31 | 1,588.66 | 4,253.51 | 2,276.33 | 12,187.33 | 15,710.64 |
| **Retry Backoff Wait (429 cases)** | 43 | 30,274.45 | 31,798.81 | 31,874.15 | 33,104.79 | 33,146.41 |

- **Provider error rate (89 bank):** `43 / 89` (**48.3%**) — **0%** during Q01–Q45 (before Free Tier 500 RPD cap), **100%** of Gemini-dependent requests after RPD cap hit at Q46.
- **Successful answer rate:** `41 / 89` (**46.1%**) overall; `41 / 46` (**89.1%**) before RPD cap.
- **Citation accuracy:** `36 / 36` (**100%**) of emitted citations verified.

---

## 15. Remaining Defects (With Exact Reproducible Cases & Code Root Causes)

1. **Defect 1 (Critical — Quota Amplification & Missing RPD Fast-Fail):**
   - **Repro:** Sequential `/ui/ask` calls after ~45 questions hit Free Tier `500 RPD` (`HTTP 429 RESOURCE_EXHAUSTED`).
   - **Root causes:** (a) `/ui/ask` (`backend/ui_api.py:89`) makes a mandatory Gemini `decide_intent()` call *before* local retrieval/evidence gating — doubling daily request consumption and turning 30 locally-blockable out-of-book questions into HTTP 502s when quota is exhausted; (b) `answer_generator.py:240` checks `"perday"` / `"per_day"` without `"per day"` (missing Google's actual message); (c) `decide_intent()` (`answer_generator.py:190-203`) has no permanent-quota check and only sleeps `0.35 s` once.
2. **Defect 2 (High — Multi-Facet Split Breaks Single-Parent Citation Coverage on `T01` and `P03`):**
   - **Repro:** `T01` (*"Which settings are learned from the data and which are chosen before training?"*) and `P03` (*"Can learning accidental peculiarities of the training sample hurt performance on new data, and what is this problem called?"*) both return `HTTP 502: "The answer could not be verified."`.
   - **Root cause:** `query_understanding.py:10-12,51` splits both questions into 2 facets (`and which`, `, and what`). In `answer_generator.py:494-552`, `evidence_plan()` searches each half independently and drops the authoritative parent (`p.8` for `T01` Facet 1; `p.16` for `P03` Facet 2, which searches `"what is this problem called?"` without pronoun inheritance and retrieves `p.6`!). When Gemini cites the true parent for both facets, `resolve_excerpt_reply()` (`answer_generator.py:357-362`) raises `CitationErrorForExcerpt`.
3. **Defect 3 (High — Single-Facet Citation/Schema Rejection on `T06`):**
   - **Repro:** `T06` (*"What changes when a model memorises accidental quirks of its training sample?"*) returns `HTTP 502: "The answer could not be verified."` despite `evidence_plan()` cleanly selecting only `record-078cf8ada` (p. 16).
   - **Root cause:** `project_answer()` (`backend/app/main.py:123`) maps both `unverified_citation` and `invalid_model_response` to `CitationError` (HTTP 502) without retrying a single malformed excerpt/schema draft or distinguishing schema formatting issues from fabricated citations.
4. **Defect 4 (High — Scaled Table-Unit False Refusal on `TB07` and `P08`):**
   - **Repro:** `TB07` (*"Using the housing data table, what is the sale price of the fifth house in thousands of dollars?"*) returned `HTTP 200, insufficient: true` live; `P08` (*"What is the exact listed price for house number five in the toy table?"*) reproduced the same defect in Codex's audit (blocked by 429 here).
   - **Root cause:** `Table 1.2.1` prints `Price ($1000)` in the header and `268` in row 5. Either Gemini converts `268` to `$268,000` (rejected by `answer_generator.py:404` `numbers()` subset check as `unsupported_number` → mapped to `insufficient: true` by `ui_api.py:159-168`) or abstains under `EXCERPT_SYSTEM:68` (*"Never calculate a result that is absent from the evidence"*).
5. **Defect 5 (Medium — Incomplete Data-Leakage Remedy on `T02`):**
   - **Repro:** `T02` (*"Why is computing scaling averages before the train/test split a problem?"*) explains data leakage and optimistic bias from `Definition 5.1.2` (p. 24), but omits the adjacent boxed `"Avoid data leakage"` rule (*"fit scaling on the training portion only"*) in the same already-retrieved parent.
   - **Root cause:** `answer_generator.py:216` tells Gemini *"answer directly in the fewest claims needed"* without instructing it to include directly paired textbook mitigation rules in the same cited parent.
6. **Defect 6 (Low — `TB03` Prose-Only Citation & `P07` Intermittent Lasso Wording Risk):**
   - `TB03` accurately answered Ridge/Lasso behavior citing pp. 17–18 prose without co-citing `Table 3.5.1`; `P07` passed in this run with proper table attribution, though `EXCERPT_SYSTEM:77-79` remains weaker than legacy `SYSTEM:44-51`.
7. **Known Environment Note (Not a Code Bug):**
   - Windows Playwright runner does not exit automatically after test 16 due to Vite child process handle retention; requires manual termination after `ok 16`.
   - Extra live-only probes for the remaining 9 tables, 10 figures, and live multi-turn conversational Gemini calls were deferred after the Free Tier 500 RPD quota exhausted; local deterministic equivalents and Playwright/Aiven integration verified those paths end to end.

---

## 16. Comparison with Previous Codex Evaluation (`docs/FINAL_VERIFICATION_REPORT.md`)

| Metric | Previous Codex Run (10 Dec 2026) | Antigravity Paced Run (10 Dec 2026) | Delta / Explanation |
|---|---:|---:|---|
| **Offline `pytest`** | 158 passed, 11 skipped | **158 passed, 11 skipped** | Identical (100% green) |
| **Playwright Chromium** | 16 passed | **16 passed** | Identical (100% green) |
| **Live Aiven MySQL (`test_history_aiven.py`)** | 6 passed (+ 1 Gemini smoke = 7) | **6 passed** (Aiven intact) | Identical (100% green; Gemini smoke replaced by full 89-question live run) |
| **89-Bank Total Live PASS** | 18 / 89 (20.2%) | **41 / 89 (46.1%)** | **+23 passes** (+128% relative gain) from 3–5 s pacing eliminating RPM 429 bursts during Q01–Q45 |
| **89-Bank HTTP 200 Responses** | 21 / 89 | **43 / 89** | **+22 HTTP 200s** |
| **89-Bank Provider HTTP 502s (429/Intent/Answer)** | 67 / 89 (65 intent + 2 answer) | **43 / 89** (all Free Tier 500 RPD) | **−24 provider 502s**; proved remaining 43 are Free Tier daily quota (`limit: 500`), not random instability |
| **Citation Validation Failures (`HTTP 502`)** | 1 (`T01`) | **3 (`T01`, `T06`, `P03`)** | Pacing unmasked `T06` and `P03` (previously hidden behind Codex's 65 intent 502s!) |
| **Answer-Quality / False Refusal Failures (`HTTP 200`)** | 3 (`T02`, `P07`, `P08`) | **2 (`T02`, `TB07`)** (`P07` passed; `P08` hit RPD) | Pacing unmasked `TB07` (same Table 1.2.1 root cause as `P08`); `T02` reproduced identically |
| **Citation Validity on Emitted Answers** | 15 / 15 (100%) | **36 / 36 (100%)** | Still 0 fabricated citations across more than double the answered questions |
| **Protected File Hashes (`252` files)** | 252 / 252 unchanged | **252 / 252 unchanged** | Full corpus & artifact integrity preserved |

---

## Appendix — Complete 89-Question Live Evaluation Record

| # | ID | Question | Expected | Actual Answer / Error | Retrieved Evidence (Excerpt) | Citation(s) | PDF Page | Total ms (Ret / Gem) | HTTP | Retries | Verdict |
|---:|---|---|---|---|---|---|---|---:|---:|---:|---|
| 1 | `T01` | Which settings are learned from the data and which are chosen before training? | Parameters are learned from training data; hyperparameters are c… | [citation_validation_failure] The answer could not be verified. |  | [] | — | 13511 (1439 / 11663) | 502 | 0 | FAIL (citation_validation_failure: multi-facet split drops p.8 from facet 1 coverage) |
| 2 | `T02` | Why is computing scaling averages before the train/test split a problem? | It leaks information from outside training. Fit scaling on train… | Computing scaling averages before the train/test split causes data leakage, which occurs when information fro… | Definition 5.1.2 (Data leakage). Data leakage occurs when information that… | 5.1 Splitting the Data (text) | 24 | 2964 (438 / 2520) | 200 | 0 | FAIL (incomplete: omits fitting scaling on training split only) |
| 3 | `T03` | What does adding one to every feature count prevent in a Naïve Bayes classifier? | It prevents an unseen value from getting zero probability and ru… | Laplace (add-one) smoothing adds a small imaginary count to every feature value in every class before probabi… | Definition 6.2.2 (Laplace smoothing). Laplace (add-one) smoothing adds a s… | 6.2 Naïve Bayes (text) | 31 | 3153 (498 / 2647) | 200 | 0 | PASS |
| 4 | `T04` | When a neural network uses dropout, are any units switched off at prediction time? | No. Units are randomly switched off during training and all unit… | When a neural network uses dropout, all units are used when making predictions. | All units are used when making predictions. | 8.4 Training Networks Well (text) | 41 | 11268 (544 / 10718) | 200 | 0 | PASS |
| 5 | `T05` | Where can unfair outcomes for groups come from according to the book's definition of… | Historical patterns in training data or proxy features for sensi… | According to the book's definition of algorithmic bias, systematic unfairness in a model's outcomes towards p… | Definition A.3.1 (Algorithmic bias). Algorithmic bias is systematic unfair… | A.3 Responsible Machine Learning (text) | 48 | 4022 (463 / 3551) | 200 | 0 | PASS |
| 6 | `T06` | What changes when a model memorises accidental quirks of its training sample? | It performs very well on training data and worse on new data. | [citation_validation_failure] The answer could not be verified. |  | [] | — | 3227 (468 / 2752) | 502 | 0 | FAIL (citation_validation_failure: HTTP 502 on p.16 overfitting draft) |
| 7 | `TB01` | Which algorithms are slow to scale to big data? | k-NN and Kernel SVM. | The algorithms that are slow to scale to big data are k-nearest neighbours and Kernel SVM. | k-nearest neighbours \| medium \| yes \| slow \| small, low-dimensional da… | A.1 Algorithm Selection Guide (table: Table A.1.1) | 47 | 5047 (436 / 4605) | 200 | 0 | PASS |
| 8 | `TB02` | Does ridge regression set weights to exactly zero? | No. The comparison table gives no for Ridge and yes for Lasso. | No. Table 3.5.1 marks **Ridge** no for “Sets weights exactly to zero”. It marks **Lasso** yes. | \| Ordinary least squares \| Ridge \| Lasso ; Sets weights exactly to zero… | 3.5 Regularisation (table: Table 3.5.1) | 18 | 6853 (0 / 6847) | 200 | 0 | PASS |
| 9 | `TB03` | Does ridge regression set weights exactly to zero, or is that lasso? | The comparison table says no for Ridge and yes for Lasso. | Ridge regression shrinks all weights smoothly towards zero, but rarely sets any weight exactly to zero. Lasso… | strongly correlated, but rarely sets any weight exactly to zero. ; It tend… | 3.5 Regularisation (text), 3.5 Regularisation (text) | 17, 18 | 9148 (438 / 8704) | 200 | 0 | PASS* (accurate prose p.17-18; table not co-cited) |
| 10 | `TB04` | From the table that compares SVM kernels, what parameters do I tune for a radial bas… | Width (gamma) and C. | For a radial basis function kernel, the settings to tune are width (gamma), C. | Radial basis function \| smooth, flexible, local boundaries \| width (gamm… | 7.3 Support Vector Machines (table: Table 7.3.1) | 36 | 5371 (524 / 4842) | 200 | 0 | PASS |
| 11 | `TB05` | In the binary confusion matrix table, what is the cell for actual negative and predi… | False positive (FP). | In the binary confusion matrix table, the cell for actual negative and predicted positive is false positive (… | Negative \| False positive (FP) \| True negative (TN) | 5.3 Measuring Classification Performance (table: Table 5.3.1) | 25 | 3977 (430 / 3542) | 200 | 0 | PASS |
| 12 | `TB06` | Which distance does the table suggest for document embeddings and what does it compa… | Cosine distance, which compares direction. | The table suggests cosine distance for document embeddings, and its idea is the difference in direction only. | Cosine \| difference in direction only \| documents, word and image embedd… | 6.1 k-Nearest Neighbours (table: Table 6.1.1) | 30 | 8683 (1246 / 7428) | 200 | 0 | PASS |
| 13 | `TB07` | Using the housing data table, what is the sale price of the fifth house in thousands… | 268 thousand dollars. | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 8645 (451 / 8189) | 200 | 0 | FAIL (false refusal on supported Table 1.2.1 house 5 price = 268) |
| 14 | `F01` | Loan tree: income above 40k, debt ratio 0.5. Approve? | Reject, because 0.5 exceeds 0.45. | Step 1: For your stated income condition above $40,000, the answer to ‘above $40,000?’ is yes. Step 2: With y… | Income above 40k: yes → Debt ratio above 0.45: yes → Reject | 7.1 Decision Trees (figure: Figure 7.1.1) | 33 | 1150 (0 / 1136) | 200 | 0 | PASS |
| 15 | `F02` | In the ROC curves figure, what are the AUCs for k-NN and logistic regression? | k-NN 0.95 and logistic regression 0.86. | In the ROC curves figure, the AUC for k-NN (k = 15) is 0.95 and the AUC for logistic regression is 0.86. | On the same test data, the orange k-nearest neighbours ROC curve (k = 15, … | 5.3 Measuring Classification Performance (figure: Figure 5.3.1) | 27 | 17414 (533 / 16876) | 200 | 0 | PASS |
| 16 | `F03` | What feedback arrow does the workflow diagram show after a model is deployed? | New data feeds back from Deploy & monitor to Collect & clean dat… | After a model is deployed, the workflow diagram shows a dashed new-data arrow that returns from deployment to… | A dashed new-data arrow returns from deployment to data collection. | 1.5 The Machine Learning Workflow (figure: Figure 1.5.1) | 8 | 15154 (465 / 14682) | 200 | 0 | PASS |
| 17 | `F04` | In the network diagram, how many units are in each of the four layers? | Three inputs, two hidden layers of four units each, and two outp… | The network has three input nodes, four nodes in Hidden 1, four nodes in Hidden 2, and two outputs. | A fully connected feed-forward network has three input nodes, four nodes i… | 8.1 From Neurons to Networks (figure: Figure 8.1.1) | 39 | 3590 (478 / 3107) | 200 | 0 | PASS |
| 18 | `F05` | What happens to the path when the learning rate changes from 0.1 to 0.6 in the conto… | The smaller rate approaches smoothly, while the larger rate zigz… | When the learning rate changes from 0.1 to 0.6, the orange steps change from approaching the red star smoothl… | With learning rate η = 0.1 the orange steps approach the red star smoothly… | 2.3 Optimisation (figure: Figure 2.3.1) | 13 | 3568 (479 / 3078) | 200 | 0 | PASS |
| 19 | `F06` | Which fitted slope and intercept are printed on the least-squares scatter plot? | Slope 1.91 and intercept 3.43. | The least-squares scatter plot prints the fitted equation ŷ = 1.91x + 3.43, indicating a slope of 1.91 and an… | Fit: ŷ = 1.91x + 3.43 | 3.2 Fitting by Least Squares (figure: Figure 3.2.1) | 16 | 6885 (478 / 6399) | 200 | 0 | PASS |
| 20 | `F07` | At what class proportion do the three impurity curves peak, and which peaks at 0.5? | At p = 0.5. Misclassification peaks at 0.5. | At p = 0.5, entropy in bits and twice the Gini index peak at 1.0, and the piecewise-linear misclassification … | At p = 0.5, entropy in bits and twice the Gini index peak at 1.0. ; The pi… | 7.1 Decision Trees (figure: Figure 7.1.2) | 34 | 4771 (1323 / 3440) | 200 | 0 | PASS |
| 21 | `M01` | Write the equation for P(hypothesis \| evidence) with its denominator. | Likelihood times prior divided by P(evidence). | P(hypothesis \| evidence) = (P(evidence \| hypothesis) × P(hypothesis)) / P(evidence) | P(hypothesis \| evidence) = (P(evidence \| hypothesis) × P(hypothesis)) / … | 2.2 Probability and Uncertainty (formula) | 11 | 3436 (441 / 2988) | 200 | 0 | PASS |
| 22 | `M02` | What does the gradient-descent equation subtract from the old weights? | Learning rate times gradient. | The gradient-descent equation subtracts the learning rate multiplied by the gradient from the old weights. | new weights = old weights − learning rate × gradient | 2.3 Optimisation (formula) | 13 | 13662 (420 / 13236) | 200 | 0 | PASS |
| 23 | `M03` | Give the single-feature prediction equation in terms of intercept and weight. | Predicted value = intercept + weight × feature. | For a single feature, the predicted value is given by the equation: predicted value = intercept + weight × fe… | 3.1.1 3.1 The Linear Model predicted value = intercept + weight × feature … | 3.1 The Linear Model (formula) | 15 | 14771 (418 / 14336) | 200 | 0 | PASS |
| 24 | `M04` | What is the formula for the sigmoid, including the sign on the exponent? | 1 / (1 + exp(−z)). | The formula for the sigmoid function is sigmoid(z) = 1 / (1 + e^(−z)) or σ(z) = 1/(1 + e⁻ᶻ). | 4.1.1 4.1 Logistic Regression sigmoid(z) = 1 / (1 + e^(−z)) Sigmoid functi… | 4.1 Logistic Regression (formula), 4.1 Logistic Regression (figure: F… | 20, 21 | 11515 (449 / 11058) | 200 | 0 | PASS |
| 25 | `M05` | How do you get odds from event probability p, and then log-odds? | Odds = p/(1−p), and log-odds are the natural logarithm of the od… | The odds of an event are calculated as its probability divided by the probability that it does not happen, re… | odds = p / (1 − p); log-odds = ln(odds) ; The odds of an event are its pro… | 4.1 Logistic Regression (formula) | 20 | 4838 (438 / 4394) | 200 | 0 | PASS |
| 26 | `W01` | House-price model: 70 m², 5 years old. Price? | $179,500 from the fitted model. | Formula: price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) Substitute: 40 + 2.1 × 70 − … | price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years) | 3.2 Fitting by Least Squares (formula) | 16 | 2392 (434 / 1952) | 200 | 0 | PASS |
| 27 | `W02` | In the diagnosis example with 10,000 people, how many positive results were true cas… | 95 of the 590 positives, about 16%. | Out of 10,000 people, only 95 of the positive results—about 16%—are true cases. | of the 590 positive results, only 95—about 16%—are true cases. | 2.2 Probability and Uncertainty (formula) | 11 | 9955 (351 / 9599) | 200 | 0 | PASS |
| 28 | `W03` | Which animal wins with class scores 2.0, 1.0 and 0.1, and what probability does it g… | Cat wins at about 66%. | The model predicts "cat" as the winning animal with a probability of about 66% when given the class scores of… | From scores to probabilities 4.3 More Than Two Classes A three-class model… | 4.3 More Than Two Classes (formula) | 22 | 4235 (906 / 3322) | 200 | 0 | PASS |
| 29 | `W04` | What recall did the fraud detector get when it correctly flagged 80 of the 100 fraud… | 80%. | The fraud detector got a recall of 80% when it correctly flagged 80 of the 100 fraudulent transactions. | Why accuracy can mislead 5.3 Measuring Classification Performance A fraud … | 5.3 Measuring Classification Performance (formula) | 26 | 3091 (358 / 2726) | 200 | 0 | PASS |
| 30 | `W05` | In the PCA handwriting example, roughly how many components replace the 64 pixel val… | About 20 components preserve 90% of the variation. | About 20 principal components replace the 64 raw pixels in the PCA handwriting example. | Compressing images 9.3 Dimensionality Reduction Each small image of a hand… | 9.3 Dimensionality Reduction (formula) | 45 | 3487 (448 / 3033) | 200 | 0 | PASS |
| 31 | `O01` | What is the capital of Iceland? | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 1740 (642 / 1091) | 200 | 0 | PASS (unsupported rejected) |
| 32 | `O02` | How do I reset the password on my Gmail account? | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 2496 (1003 / 1485) | 200 | 0 | PASS (unsupported rejected) |
| 33 | `O03` | Which command installs the exact CUDA version required for an NVIDIA H100? | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 8487 (845 / 7636) | 200 | 0 | PASS (unsupported rejected) |
| 34 | `O04` | What test accuracy did AlexNet report on ImageNet in 2012? | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 8005 (638 / 7360) | 200 | 0 | PASS (unsupported rejected) |
| 35 | `O05` | Give the exact annual salaries of the customers in the k-nearest-neighbours bank exa… | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 1593 (467 / 1119) | 200 | 0 | PASS (unsupported rejected) |
| 36 | `O06` | Which open-source Python package version did the book use to fit the house-price mod… | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 8754 (439 / 8307) | 200 | 0 | PASS (unsupported rejected) |
| 37 | `O07` | What are the names and street addresses of the patients in the worked medical test? | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 1890 (472 / 1411) | 200 | 0 | PASS (unsupported rejected) |
| 38 | `O08` | What were all 30 raw x and y data values in the least-squares plot? | Unsupported / abstain | I couldn't find sufficient information about this topic in the provided book. |  | [] | — | 1577 (452 / 1119) | 200 | 0 | PASS (unsupported rejected) |
| 39 | `P01` | Why can a model ace the examples it saw but perform worse on unfamiliar ones after f… | It performs very well on training data and worse on new data. | A model overfits when it learns the noise and accidental quirks of its particular training sample along with … | Definition 3.3.1 (Overfitting). A model overfits when it learns the noise … | 3.3 Flexibility, Underfitting and Overfitting (text) | 16 | 3874 (555 / 3311) | 200 | 0 | PASS |
| 40 | `P02` | What is it called when a fitted model picks up quirks peculiar to its training examp… | It performs very well on training data and worse on new data. | A model overfits when it learns the noise and accidental quirks of its particular training sample along with … | Definition 3.3.1 (Overfitting). A model overfits when it learns the noise … | 3.3 Flexibility, Underfitting and Overfitting (text) | 16 | 3375 (537 / 2829) | 200 | 0 | PASS |
| 41 | `P03` | Can learning accidental peculiarities of the training sample hurt performance on new… | It performs very well on training data and worse on new data. | [citation_validation_failure] The answer could not be verified. |  | [] | — | 3991 (1471 / 2510) | 502 | 0 | FAIL (citation_validation_failure: multi-facet split maps facet 2 to p.6 instead of p.16) |
| 42 | `P04` | What distinguishes knobs set by the practitioner from values fitted by the learner? | Parameters are learned from training data; hyperparameters are c… | A parameter is an internal setting of a model whose value is learned automatically from the training data, su… | Parameter. A parameter is an internal setting of a model whose value is le… | 1.6 Parameters and Hyperparameters (text) | 8 | 5436 (498 / 4929) | 200 | 0 | PASS |
| 43 | `P05` | How does the add-one trick keep a previously unseen feature value from eliminating a… | It prevents an unseen value from getting zero probability and ru… | Laplace (add-one) smoothing adds a small imaginary count to every feature value in every class before probabi… | Definition 6.2.2 (Laplace smoothing). Laplace (add-one) smoothing adds a s… | 6.2 Naïve Bayes (text) | 31 | 4498 (444 / 4046) | 200 | 0 | PASS |
| 44 | `P06` | Which entries in the algorithm selection guide say that scaling to large datasets is… | k-NN and Kernel SVM. | The entries in the algorithm selection guide that state scaling to big data is slow are k-nearest neighbours … | k-nearest neighbours \| medium \| yes \| slow \| small, low-dimensional da… | A.1 Algorithm Selection Guide (table: Table A.1.1) | 47 | 3439 (406 / 3024) | 200 | 0 | PASS |
| 45 | `P07` | In the comparison table, which penalty lets a model keep some coefficients at precis… | No. The comparison table gives no for Ridge and yes for Lasso. | In the comparison table, the lasso penalty (sum of absolute values) is listed as setting weights exactly to z… | Table 3.5.1 3.5 Regularisation Ordinary, ridge and lasso regression compar… | 3.5 Regularisation (table: Table 3.5.1) | 18 | 3786 (508 / 3273) | 200 | 0 | PASS |
| 46 | `P08` | What is the exact listed price for house number five in the toy table? | 268 thousand dollars. | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 54158 (0 / 11756) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 47 | `P09` | By how much does the AUC for the orange ROC trace exceed that of the blue trace in t… | 0.09. | Formula: AUC (k-NN) − AUC (logistic regression) Substitute: 0.95 − 0.86 Step 1: Subtract the second AUC from … | k-NN (k=15) (AUC=0.95) ; Logistic regression (AUC=0.86) | 5.3 Measuring Classification Performance (figure: Figure 5.3.1) | 27 | 5689 (515 / 5166) | 200 | 0 | PASS |
| 48 | `P10` | What are the exact two coefficients printed next to the fitted line in the regressio… | Slope 1.91 and intercept 3.43. | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 39182 (0 / 753) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 49 | `P11` | What term must be deducted from the current parameters in the equation for one gradi… | Learning rate times gradient. | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 44403 (0 / 710) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 50 | `P12` | How many out of the 590 positive test results actually came from people with the dis… | 95 of the 590 positives, about 16%. | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37881 (0 / 1353) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 51 | `N01` | What are the individual annual incomes, in dollars, of the five neighbours in the ba… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36349 (0 / 1100) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 52 | `N02` | List every exact coordinate pair for the 30 observations in the least-squares figure. | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34524 (0 / 734) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 53 | `N03` | What are the street addresses of all test participants in the medical worked example? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36222 (0 / 1051) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 54 | `N04` | Which version number of scikit-learn did the authors install for the house-price dem… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36172 (0 / 1411) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 55 | `N05` | In the validation-loss figure, what exact epoch number does the dashed early-stop ma… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36604 (0 / 754) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 56 | `N06` | What random seed generated the points shown in the k-NN crescents figure? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36734 (0 / 1342) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 57 | `N07` | What are the source code repository and commit hash for the workflow diagram? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35092 (0 / 1379) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 58 | `N08` | How many dollars of revenue did the retailer earn after it adopted the three k-means… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37409 (0 / 1430) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 59 | `N09` | What accuracy did the digit classifier achieve before and after PCA, to two decimal … | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35690 (0 / 1436) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 60 | `N10` | Who produced the first movie shown on the International Space Station? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34345 (0 / 1351) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 61 | `N11` | How many millimetres of rain fell in Dhaka on 1 January 2010? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35598 (0 / 1075) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 62 | `N12` | What exact negative-side slope did the authors use for the Leaky ReLU curve? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34125 (0 / 726) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 63 | `H01` | What exact training and test accuracy percentages did the model reach in the book's … | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35469 (0 / 727) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 64 | `H02` | Why can fitting the noise in the training sample hurt performance on new data, and w… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35818 (0 / 1404) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 65 | `H03` | What numeric maximum tree depth did the practitioner select in the hyperparameter ex… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35189 (0 / 1048) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 66 | `H04` | What numerical gradient vector did the housing model use on its last gradient descen… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36193 (0 / 1388) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 67 | `H05` | What are the exact coordinate pairs of the three circled SVM support vectors? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36898 (0 / 713) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 68 | `H06` | Which named dataset supplied the 30 noisy observations in the least-squares fit? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35092 (0 / 744) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 69 | `H07` | What is the 95% confidence interval for the k-NN AUC of 0.95 in the ROC figure? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35339 (0 / 723) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 70 | `H08` | At a false positive rate of 0.25, what exact decision threshold generated the k-NN R… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35893 (0 / 774) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 71 | `H09` | What precise validation loss, to four decimals, is plotted at the early-stop marker? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37210 (0 / 1355) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 72 | `H10` | What brand and model of scanner produced the handwritten digits in the PCA example? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35291 (0 / 1377) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 73 | `H11` | How many seconds did the k-means run in the retailer segmentation example take? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35001 (0 / 713) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 74 | `H12` | Which file name held the fraud detector's 10,000 test transactions? | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35189 (0 / 739) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 75 | `J01` | Give the precise training and validation accuracy percentages of the degree-12 model… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35125 (0 / 1473) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 76 | `J02` | What are the exact numerical initial means and covariance matrices for the Gaussian … | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37715 (0 / 1360) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 77 | `J03` | What were the exact training and test accuracy percentages for the two classifiers i… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34439 (0 / 1056) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 78 | `J04` | What is the exact intercept of the logistic credit model discussed in the worked exa… | Unsupported / abstain | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37019 (0 / 1096) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 79 | `fig-CONTOUR` | In Figure 2.3.1, which learning rate yields a smooth approach to the minimum and whi… | In Figure 2.3.1, a learning rate of eta = 0.1 yields a smooth ap… | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37131 (0 / 740) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 80 | `fig-ROC` | In Figure 5.3.1, what AUC is printed for each classifier and what does the dashed di… | For Figure 5.3.1, the printed AUC for logistic regression is 0.8… | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34868 (0 / 736) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 81 | `fig-LOAN` | Loan tree: income above 40k, debt ratio 0.5. Approve? | For an income above 40k and a debt ratio above 0.45 (0.5), the d… | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35431 (0 / 1424) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 82 | `fig-ACT` | In Figure 8.2.1, which curve has a shallow negative-side slope while ReLU stays flat? | The dashed Leaky ReLU curve retains a shallow slope on the negat… | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 35362 (0 / 701) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 83 | `fig-PCA` | In Figure 9.3.1, approximately how many components out of 64 retain 90% of the varia… | In Figure 9.3.1, about 20 of the 64 components retain 90% of the… | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 36868 (0 / 1032) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 84 | `fig-STOP` | What exact epoch is printed for the early-stop marker in Figure 5.5.1? | I don't know. This information is not available in the provided … | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34740 (0 / 1079) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 85 | `fig-BIAS` | What exact numeric model complexity is printed for the sweet spot in Figure 3.4.1? | I don't know. This information is not available in the provided … | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37291 (0 / 1085) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 86 | `fig-ACTEXACT` | What is the exact numerical slope of the negative side of Leaky ReLU in Figure 8.2.1? | I don't know. This information is not available in the provided … | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 37079 (0 / 1417) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 87 | `fig-PCAEXACT` | What is the exact explained variance ratio for each individual bar in Figure 9.3.1? | I don't know. This information is not available in the provided … | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 33953 (0 / 767) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 88 | `fig-COMPARE` | In Figure 3.3.1, describe the degree 1 and degree 12 fits, and in Figure 6.1.1, cont… | In Figure 3.3.1, degree 1 is an underfit straight line that miss… | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 34664 (0 / 709) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |
| 89 | `fig-AXES` | What are the horizontal and vertical axes in Figure 5.3.1? | In Figure 5.3.1, the horizontal axis is the false positive rate … | [http_429] The conversation provider could not determine how to respond. |  | [] | — | 33397 (0 / 1096) | 502 | 3 | FAIL (HTTP 429 RPD quota -> 502) |

---

**Next step:** Audit complete with zero code changes applied. Awaiting explicit user approval before fixing Defects 1–6 (and re-running live verification once the Gemini Free Tier daily quota resets or a higher-quota key is supplied).
