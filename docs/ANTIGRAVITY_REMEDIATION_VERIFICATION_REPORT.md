# NidusLab — Phase 13 Final Verification Defect Remediation Report

**Completed:** 10 December 2026 (Asia/Dhaka)  
**Authoritative Audit Baseline:** [ANTIGRAVITY_FINAL_LIVE_TEST_REPORT.md](ANTIGRAVITY_FINAL_LIVE_TEST_REPORT.md)  
**Repository:** `https://github.com/SASagorAhmed/niduslab-pdf-rag-system.git` (`master`)  
**Approval Status:** Remediation completed and verified locally, in browser, and on live Aiven MySQL. **Live Gemini re-grading of the 8 Gemini-dependent probes awaits Free Tier 500 RPD quota reset (or a higher-quota key). Deployment remains pending explicit user approval.**

---

## 1. Defects Remediated & Separate Logical Commits

| Commit | Scope | Changes Implemented |
|---|---|---|
| `6195819` | **Defect 1 — Gemini Quota Amplification & Daily Quota Fast-Fail** | Added `is_permanent_quota_limit(exc, status)` in `backend/app/answer_generator.py` matching `"per day"` (with space), `"perday"`, `"per_day"`, `"limit: 0"`, and `"daily"` across `exc.details`, `exc.message`, and `str(exc)`. Applied it to both `decide_intent()` and `generate()` for immediate fast-fail with zero wasted retries. Restored `open_gemini()` SDK timeout to `25000 ms`. Updated `backend/ui_api.py` to skip redundant `decide_intent()` calls on standalone `exact_table` lookups, standalone deterministic calculations (`house_price`, `roc_auc_difference`), and standalone `requested_detail_unsupported` exact-detail requests. Added regression tests in `test_adaptive_rag.py` and `test_chat_intent.py`. |
| `453af38` | **Defects 2, 3, & 4 — `T01`, `P03` Multi-Facet Coverage & Pronoun Inheritance; `T06` Schema-Constrained Excerpts** | Expanded dependent back-reference matching (`DEPENDENT_REF`) in `backend/app/query_understanding.py` to inherit prior facets on demonstrative references (`this problem`, `that issue`, `which are chosen`, etc.). Updated `evidence_plan()` in `backend/app/answer_generator.py` to preserve single-parent `direct_parent_evidence` without destructive facet splitting. Added dynamic JSON Schema `enum` constraints (`excerpt_response_schema`) for `source_id`, `excerpt_id`, and `facet_ids` inside `GeminiClient.generate()`, plus a single retry on malformed/mismatched structured JSON (`valid_excerpt_draft`) while keeping Python's strict `verified_answer()` and `resolve_excerpt_reply()` untouched. Added regression tests in `test_adaptive_rag.py`. |
| `e619c87` | **Defects 5 & 6 + `TB03` / `P07` Improvements** | Added inflection-normalized matching in `named_table_witnesses()` (`backend/app/table_evidence.py`) so `"set weights exactly to zero"` anchors `Table 3.5.1` for `TB03`. Added `table_scaled_numbers()` in `backend/app/answer_generator.py` permitting verified `$1000` unit-equivalent figures only when a cited table header explicitly specifies `($1000)` (fixing `TB07`/`P08` while still rejecting arbitrary invented numbers). Added `has_unqualified_lasso_zero_claim()` (`imprecise_scope`) in `verified_answer()` for `P07`. Strengthened `EXCERPT_SYSTEM` and conversation prompt instructions for scaled table units, directly paired textbook guidelines/preventive callouts (`T02`), and Ridge/Lasso table+prose co-citation & capability scope. Added regression tests in `test_answer_generator.py`. |

---

## 2. Verification Results (Strictly Separated by Execution Mode)

### A. Offline / Mocked Backend Suite (`pytest`)
- **Command:** `.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider` (with `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`)
- **Result:** **172 passed, 11 skipped, 0 failed** in `60.54 s` (up from `158 passed`; `+14` new passing regression tests covering all 6 defects + `TB03` + `P07`).
- **Contract preservation:** All `POST /ask` contract, error sanitization, hybrid timing, calculator, citation rejection (`unknown` source ID → HTTP 502), and strict book-only intent tests passed with zero regressions.

### B. Local Integration Verification (Real Corpus, MiniLM, Cross-Encoder, Copied ChromaDB — 0 Gemini Calls)
- **Post-fix `evidence_plan()` verification:**
  - `T01`: `facets=1, failure=None, parents=[[(8, 'text', '')]]` (fixed from 2-facet split that dropped p. 8).
  - `P03`: `facets=1, failure=None, parents=[[(16, 'text', '')]]` (fixed from 2-facet split that mapped Facet 2 to p. 6).
  - `TB03`: `facets=1, failure=None, parents=[[(18, 'table', 'Table 3.5.1'), (18, 'text', ''), (17, 'text', ''), (19, 'text', '')]]` (`Table 3.5.1` now anchored first).
  - `T02` (p. 24, p. 28), `T06` (p. 16), `TB07` (p. 16, Table 1.2.1 p. 6), `P08` (Table 1.2.1 p. 6), `P07` (Table 3.5.1 p. 18 + prose): all resolved cleanly.
- **Standalone out-of-book local blocking under simulated 429 quota outage (40 unsupported bank cases):**
  - `/ui/ask`: **31 / 40 (77.5%) blocked locally with 0 Gemini calls** (up from **0 / 40** pre-remediation!).
  - `/ask`: **38 / 40 (95.0%) blocked locally with 0 Gemini calls** (unchanged).
- **ChromaDB & corpus integrity (`evaluation.phase13_qa integrity`):**
  - `177/177` unique records, `177/177` exact original 384d vectors, `177/177` documents & metadata, `177/177` parent links, **`252/252` protected file hashes unchanged** (original PDF, 15 tables, 18 figures, `transcription-v2`, embeddings, and ChromaDB untouched).

### C. Frontend Production Build & Real-Backend Playwright Suite
- **Production build (`npm.cmd run build`):** **PASSED** (`10.54 s`, 2,501 modules transformed; existing Vite `"use client"` & chunk-size warnings only).
- **Playwright Chromium (`NIDUS_REAL_BACKEND=1`, `NIDUS_REAL_VISUALS=1`):** **16 / 16 PASSED** across all 9 specs (`book-visuals`, `conversation-context`, `evidence`, `followups`, `history`, `phase13` [`frontend_ms: 299 ms`, `citation_to_pdf_canvas_ms: 1,388 ms`], `strict-book-intent`, `table-inventory` [all 15 tables in `8.1 s`], and `workspace` [real FastAPI `$179,500` calculation]).

### D. Live Aiven MySQL Integration (`tests/test_history_aiven.py`)
- **Command:** `NIDUS_LIVE_HISTORY=1 pytest -q -p no:cacheprovider tests/test_history_aiven.py`
- **Result:** **6 / 6 PASSED** in `227.64 s` (`3m 47s`).
- **Existing record isolation check:** Pre-test and post-test read-only counts matched identically (`anonymous_users: 2`, `conversations: 1`, `messages: 21`, `message_sources: 3`, `message_figures: 2`). Zero existing Aiven rows deleted or modified.

### E. Focused Live Gemini Probes (4–5.5 s Pacing — Actual Observed Results)

| Case | Endpoint | HTTP | Category | Latency (ms) | Gemini Calls (Intent+Ans) | Pages | Observed Outcome |
|---|---|---:|---|---:|---|---|---|
| `TB02` | `/ui/ask` | **200** | `None` | **5.2** | `0 + 0` | `[18]` | **PASS** — answered locally via `Table 3.5.1` with 0 Gemini calls |
| `W01` | `/ui/ask` | **200** | `None` | **689.0** | `0 + 0` | `[16]` | **PASS** — `$179,500` computed deterministically with 0 Gemini calls |
| `P09` | `/ui/ask` | **200** | `None` | **677.7** | `0 + 0` | `[27]` | **PASS** — `0.09 AUC units` computed deterministically with 0 Gemini calls |
| `O05` | `/ui/ask` | **200** | `None` | **696.3** | `0 + 0` | `[]` | **PASS** — exact-detail unsupported query blocked locally (`insufficient: true`) with 0 Gemini calls |
| `ask-W01` | `/ask` | **200** | `None` | **483.6** | `0 + 0` | `[16]` | **PASS** — exact assessment contract preserved |
| `ask-O05` | `/ask` | **200** | `None` | **463.4** | `0 + 0` | `[]` | **PASS** — exact assessment contract preserved |
| `T01`, `T02`, `T06`, `P03`, `TB07`, `P08`, `TB03`, `P07`, `TB01`, `F01` | `/ui/ask` | **502** | `quota_429_fast_fail` | **200.9–1,163.7** | `1 + 0` | `[]` | **Quota blocked (Free Tier 500 RPD still exhausted)** — fast-failed cleanly in `<1.2 s` with 0 wasted retries (down from ~35 s pre-fix); **0 citation failures, 0 timeouts, 0 answer-quality failures observed** |

---

## 3. Honest Remaining Limitation & Next Gate

- **Live Gemini re-grading blocked only by external Google AI Studio Free Tier 500 RPD daily quota:** Because earlier audit runs exhausted the 500 requests/day Free Tier quota on `gemini-3.5-flash-lite`, live Gemini generation could not run for the 10 Gemini-dependent probes (`T01`, `T02`, `T06`, `P03`, `TB07`, `P08`, `TB03`, `P07`, `TB01`, `F01`). Every structural fix, evidence plan, schema constraint, unit-scale verifier, Lasso scope guard, and fast-fail path has been verified through automated offline tests (`172 passed`), real-corpus local integration, Playwright (`16 passed`), and live Aiven (`6 passed`).
- **Recommended next step before deployment:** Once the Free Tier daily quota resets (or with a billed/higher-quota key), re-run `verify_remediation_live.py` on those 10 live Gemini probes to record live HTTP 200 answer-quality confirmation alongside these offline/local/Aiven/Playwright proofs.
- **Deployment status:** Not deployed. Awaiting explicit user approval.

---

## 4. Follow-Up Fix: Conceptual Comparison vs Numeric Difference Routing (Q11 / Figure 8.2.1)

**Date:** 10 December 2026 (Asia/Dhaka)  
**Files Changed:** `backend/app/calculator.py`, `backend/tests/test_calculator.py` (no embeddings, chunks, PDF, or ChromaDB changes)

### Root Cause
`CALCULATION` in `backend/app/calculator.py` previously matched `\b(?:what(?:'s| is)|find)\s+the\s+(?:sum|product|quotient|difference)\b` unconditionally. As a result, conceptual comparison questions phrased as `"What is the difference between X and Y?"` (including Q11 on `Figure 8.2.1`) returned `calculation_intent = "unsupported"` and short-circuited to `calculation_unsupported` (`insufficient: true`) before Gemini was ever called.

### Fix Applied
- Removed unqualified `difference` from `CALCULATION` while retaining `sum`, `product`, `quotient`, arithmetic verbs, `by how much / how much higher|lower|more|less`, and explicit operator expressions.
- Added `is_numeric_difference(question)` combining `DIFFERENCE_REQUEST` (`what's/what is/find the [... ]difference`) with `NUMERIC_DIFFERENCE` (explicit quantitative/arithmetic qualifiers such as `numerical`, `exact`, `percentage`, `relative`, `absolute` difference; `difference in price|cost|score|accuracy|auc|parameters|...`; or `difference between|of <quantity> and <quantity>`).
- Preserved `house_price` and `roc_auc_difference` precedence and all calculation safety checks unchanged.
- Added 18 regression tests in `backend/tests/test_calculator.py` covering conceptual comparisons, visual-parameter comparisons, numeric difference rejections, ROC AUC difference routing, and the Figure 8.2.1 RAG + quotation-verification pipeline.

### Verification Results (Separated by Mode)

1. **Offline Backend Regression Suite (`pytest -q -p no:cacheprovider`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`):**
   - **190 passed, 11 skipped, 0 failed** in `47.39 s`.
2. **Corpus & Protected File Integrity (`evaluation.phase13_qa integrity`):**
   - `177/177` unique records, `177/177` exact 384d vectors, `177/177` documents/metadata/parent links, **`252/252` protected file hashes unchanged**.
3. **Live `POST /ask` Verification (Against Real Local Backend + Live Gemini API):**

| Case | Question | HTTP | Latency | Verified Sources | Observed Result |
|---|---|---:|---:|---|---|
| `Q11` | What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1? | **200** | 3.39 s | `Figure 8.2.1`, `8.2 Activation Functions`, p. 39 (`figure`) | **PASS** — ReLU flat at zero for negative `z`, dashed Leaky ReLU retains a shallow slope, coincide on positive side |
| `Bias vs Variance` | What is the difference between bias and variance? | **200** | 2.15 s | `3.4 The Bias–Variance Trade-off`, p. 17 (`text`) | **PASS** — grounded book definitions |
| `L1 vs L2` | What is the difference between L1 and L2 regularization? | **200** | 0.46 s | `[]` | **PASS (Strict Book-Only)** — `calculation_intent = None`; corpus contains **0 occurrences** of `L1` or `L2`, so evidence gate properly refused rather than using external ML knowledge |
| `Ridge vs Lasso` | What is the difference between Ridge and Lasso regularization? | **200** | — | `Table 3.5.1` (p. 18), `3.5 Regularisation` (pp. 17–18) | **PASS** — complete grounded comparison using the textbook's actual terminology |
| `Supervised vs Unsupervised` | What is the difference between supervised and unsupervised learning? | **200** | 2.92 s | `1.3 Types of Learning`, p. 6 (`text`) | **PASS** — grounded book definitions |
| `Bagging vs Boosting` | What is the difference between bagging and boosting? | **200** | 3.21 s | `Table 7.2.1`, `7.2 Ensemble Methods`, p. 35 (`table`) | **PASS** — grounded table comparison |
| `CNN vs RNN` | What is the difference between CNN and RNN? | **200** | 2.88 s | `8.5 Specialised Architectures`, p. 41 (`text`) | **PASS** — grounded book comparison |
| `House Price Calc` | House-price model: 70 m², 5 years old. Price? | **200** | 0.48 s | `3.2 Fitting by Least Squares`, p. 16 (`formula`) | **PASS** — `179.5 thousand dollars ($179,500)` (0 Gemini calls) |
| `ROC AUC Diff Calc` | What is the difference between k-NN and logistic regression AUC in Figure 5.3.1? | **200** | 0.55 s | `Figure 5.3.1`, `5.3 Measuring Classification Performance`, p. 27 (`figure`) | **PASS** — `0.09 AUC units` (0 Gemini calls) |
| `Numeric Diff Safety` | What is the difference between 10 and 4? | **200** | 0.49 s | `[]` | **PASS** — blocked as `calculation_unsupported` (0 Gemini calls) |

4. **Live Frontend Verification (Real Chrome via Playwright against `http://127.0.0.1:5173/` + Live `http://127.0.0.1:8000`):**
   - Submitted `"What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1?"`.
   - Grounded explanation rendered in chat with `View References (1)`.
   - Original `Figure 8.2.1` image loaded inline (`/ui/book-visual?kind=figure&page=39&label=Figure+8.2.1&section=8.2+Activation+Functions&image=true`, `complete: true`, `645×277`).
   - Clicking the `Figure 8.2.1 · PDF page 39` card opened the embedded Reference Reader directly to **PDF page `39 / 48`** with rendered PDF canvas (`567×810`) displaying Section 8.2 Activation Functions and Figure 8.2.1.
- **Git / Deployment Status:** Changes remain local (not pushed, not deployed) awaiting explicit user approval.

---

## 5. Full Textbook Formula Calculator Coverage & 20-Question Benchmark (`Q1`–`Q20`)

**Date:** 10 December 2026 (Asia/Dhaka)  
**Files Changed:** `backend/app/calculator.py`, `backend/app/answer_generator.py`, `backend/ui_api.py`, `backend/tests/test_calculator.py` (0 corpus, chunk, PDF, or ChromaDB edits)

### Book Coverage Audit (48/48 Pages Verified)
- Verified `records.jsonl` covers **48/48 PDF pages** (`0` missing pages), **162 complete parent records** (`15` tables, `18` figures, `7` formulas, `10` worked examples, `112` text), and **177 searchable segments/vectors** in ChromaDB. No chunking or embedding regeneration was required.
- Identified three routing/coverage gaps across the 20-question assessment benchmark (`Q1`–`Q20`):
  1. `Q14` (*Calculate recall for 80 out of 100 fraudulent transactions*): `Table 5.3.2` (p. 26) defines Recall, Precision, Accuracy, Specificity, and F1, but `calculator.py` lacked a `classification_metric` calculator and rejected `Q14` as `calculation_unsupported`.
  2. `Q16` (*Gradient descent new weight*): Equation `2.3.1` (p. 13) existed only in `scenario_reasoning.py`, causing `POST /ask` to reject `Q16` as `calculation_unsupported`.
  3. `Q10` (*In Figure 5.3.1, which classifier has the higher AUC?*): Bare `higher`/`lower` in `DIFFERENCE` routed `Q10` to `roc_auc_difference` (`0.09 AUC units`) instead of RAG + Gemini.

### Fixes Implemented
- Added source-bound deterministic `Decimal` Python calculators in `backend/app/calculator.py` for `classification_metric` (`Table 5.3.2`, p. 26), `gradient_update` (Eq. `2.3.1`, p. 13), `linear_model` (Eq. `3.1.1`, p. 15), `sigmoid` (Eq. `4.1.1`, p. 20), `odds_log_odds` (p. 20), and `rmse` (p. 18), with strict input validation and verified line-level evidence checks.
- Added post-evidence-gate same-section formula-parent inclusion in `backend/app/answer_generator.py` (never bypassing the evidence gate).
- Replaced hardcoded `{"house_price", "roc_auc_difference"}` checks in `backend/ui_api.py` with `SUPPORTED_CALCULATIONS` while keeping multi-turn `scenario_answer` follow-ups intact.
- Tightened `DIFFERENCE` in `backend/app/calculator.py` so qualitative `"which ... higher"` questions (`Q10`) route to RAG + Gemini while quantitative differences (`Q15`, `"by how much ... exceed"`) remain deterministic.

### Verification Results (Separated by Mode)
1. **Offline Backend Regression Suite (`pytest -q -p no:cacheprovider`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`):**
   - **210 passed, 11 skipped, 0 failed** in `48.37 s`.
2. **Corpus & Protected File Integrity (`evaluation.phase13_qa integrity`):**
   - **`177/177`** exact vectors/records/metadata/parent links; **`252/252` protected file hashes unchanged**.
3. **Complete 20-Question Live `POST /ask` Benchmark (`Q1`–`Q20` — 20/20 PASS):**
   - **Text (`Q1`–`Q4`):** **4/4 PASS** — `Q1` (p. 5), `Q2` (p. 8), `Q3` (p. 16), `Q4` (p. 31).
   - **Tables (`Q5`–`Q8`):** **4/4 PASS** — `Q5` (`Table A.1.1`, p. 47), `Q6` (`Table 3.5.1`, p. 18), `Q7` (`Table 1.2.1`, p. 6: `268 thousand dollars`), `Q8` (`Table 5.3.1`, p. 25).
   - **Figures (`Q9`–`Q12`):** **4/4 PASS** — `Q9` (`Figure 7.1.1`, p. 33: `Reject`), `Q10` (`Figure 5.3.1`, p. 27: `k-NN 0.95 vs Logistic Regression 0.86`), `Q11` (`Figure 8.2.1`, p. 39), `Q12` (`Figure 9.3.1`, p. 45: `~20 of 64`).
   - **Math (`Q13`–`Q16`, all 0-Gemini deterministic Python, `0.40–0.54 s`):** **4/4 PASS** — `Q13` (`$179,500`, p. 16), `Q14` (`0.8 (80%)`, `Table 5.3.2`, p. 26), `Q15` (`0.09 AUC units`, `Figure 5.3.1`, p. 27), `Q16` (`1.4`, Eq. `2.3.1`, p. 13).
   - **Unsupported (`Q17`–`Q20`, all 0-Gemini local blocks, `0.31–0.49 s`):** **4/4 PASS** — all returned exact `I don't know. This information is not available in the provided book.` with `sources: []`.
4. **Live Frontend Verification (Real Chrome via Playwright at `http://127.0.0.1:5173/`):**
   - `Q14` rendered `0.8 (80%)` with inline `Table 5.3.2` card (`PDF page 26`).
   - `Q16` rendered `Result: 1.4.` with `View References (1)` (`2.3 Optimisation`, PDF page 13).
- **Git / Deployment Status:** Changes remain local (not committed, not pushed, not deployed) awaiting explicit user approval.
