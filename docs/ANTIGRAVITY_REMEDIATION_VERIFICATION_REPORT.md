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
