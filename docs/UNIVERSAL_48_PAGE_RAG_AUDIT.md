# NidusLab — Universal 48-Page Book-Wide RAG Audit & Verification Report

**Date:** 10 December 2026 (Asia/Dhaka)  
**Scope:** Complete 48-page `Machine_Learning_Essentials.pdf` textbook (`transcription-v2`, 162 complete parent records, 177 searchable chunks/vectors)  
**Preservation Status:** Original PDF, 177 vectors, ChromaDB collection, MiniLM, cross-encoder, Aiven MySQL data, and `POST /ask` contract preserved untouched (`252/252` protected file hashes verified unchanged).  
**Git / Deployment Status:** Changes verified locally; **not committed, not pushed, not deployed** (awaiting user approval).

---

## 1. Executive Audit Summary & Root Causes Fixed

A full end-to-end audit across all 48 PDF pages proved that MiniLM embeddings and ChromaDB already cover **48 / 48 pages** (`0` missing pages, `0` duplicate IDs, `48/48` self-probe retrieval in top-5). The real user-facing failures — including HTTP 502 `"The assistant could not verify this answer against the book. Try rephrasing the question."` on `"How does the book explain Bagging versus boosting?"` and `no_qualifying_parent` on `"Explain the graph on page 39."` — were caused by **six universal pipeline defects**, all fixed generically without hardcoding any chapter or topic:

1. **Multi-Facet Synthesis Citation Rejection (`backend/app/answer_generator.py` — `resolve_excerpt_reply` & `valid_excerpt_draft`):**
   - *Root cause:* When a comparison query split into 2 facets (e.g. Bagging + Boosting), a shared comparison parent (`Table 7.2.1`) landed in Facet 1's `coverage[0]` while Facet 2's top-2 budget (`[:2]`) held two prose parents (`coverage[1]`). When Gemini wrote a verified synthesis claim citing `Table 7.2.1` with `facet_ids: [1, 2]` (while Facet 1 and Facet 2 were *already* independently covered by Claims 1 and 2), `resolve_excerpt_reply()` threw `CitationErrorForExcerpt` (`unverified_citation` → HTTP 502) because `Table 7.2.1` was only in `coverage[0]`.
   - *Fix:* Validate that every `facet_id` is in `1..len(coverage)` and at least one listed `facet_id` overlaps the claim's cited verified parent(s), while counting a facet as covered **only** when `coverage[n - 1] & cited_ids` is non-empty. Citation and multi-facet coverage strictness remain 100% intact.
2. **Page-Referenced Queries Missing Metadata (`backend/app/answer_generator.py` — `page_witnesses` & Gemini evidence payload):**
   - *Root cause:* Queries such as `"Explain the graph on page 39."` failed retrieval because 1-based `pdf_page` lives in metadata rather than embedded text, and Gemini's evidence JSON omitted `pdf_page` / `section`.
   - *Fix:* Added universal `page_witnesses()` (PDF pages `1..48`, respecting figure/table cues without overriding `requested_detail_unsupported`) and included verified server-owned `pdf_page` and `section` in each Gemini evidence parent.
3. **Multi-Section Dependent Facets Short-Circuited (`backend/app/answer_generator.py` — `evidence_plan`):**
   - *Root cause:* On `"What is overfitting and how does regularisation help prevent it?"`, `direct_parent_evidence` on page 16 short-circuited and dropped page 17 (`Definition 3.5.1 (Regularisation)`), and `DEPENDENT_REF` concatenation (`", and "`) caused `direct_witness` to pick page 16 again on Facet 2.
   - *Fix:* Do not short-circuit multi-facet planning when a secondary facet asks about a defined textbook term whose definition parent is outside `original.support`, and merge facet-own evidence when `DEPENDENT_REF` concatenation triggers `direct_parent_evidence`.
4. **Universal US→UK Book Spelling & Conversational Wrapper Variants (`backend/app/query_understanding.py`):**
   - *Root cause:* The book uses British English (`Regularisation`, `Optimisation`, `Neighbours`, `Generalisation`, `Specialised`), while users often type American English (`Regularization`, `Optimization`, `Neighbors`) or conversational wrappers (`"How does the book explain ..."`).
   - *Fix:* Added bounded `search_variants()` (max 3 variants, strictly checking attested book text, preserving numbers/negation/entities, and never confusing `machine language` with `machine learning`) used by `retry_evidence()` at the exact same relevance thresholds.
5. **Bounded Single-Pass Verification Recovery (`backend/app/answer_generator.py`):**
   - *Root cause:* Recoverable verification rejections (`unverified_citation`, `invalid_model_response`, `unsupported_number`, `missing_approximation`, `imprecise_scope`) immediately failed without a correction pass, and `valid_excerpt_draft()` did not validate empty answered claims or mismatched `facet_ids`.
   - *Fix:* Hardened `valid_excerpt_draft()` and added at most **one** bounded correction attempt (`RECOVERY_FEEDBACK`) with full strict revalidation by `verified_answer()`.
6. **Accurate Internal Failure Logging & Non-Misleading UI Error Message (`backend/ui_api.py`, `frontend/src/api.ts`):**
   - *Fix:* Logged exact internal rejection status in `ui_api.py` and replaced `'Try rephrasing the question.'` in `frontend/src/api.ts` with `'The assistant could not complete citation verification against the book. Please try again.'`.

---

## 2. Complete 48-Page Coverage Table (`Machine_Learning_Essentials.pdf`)

| PDF Page | Text Extracted | Chunks Available | Figures | Tables | Retrieval Tested |
|---:|---|---:|---|---|---|
| 1 | Yes (226 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 2 | Yes (1957 chars) | 2 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 3 | Yes (4105 chars) | 9 (4 parents) | — | — | PASS (rank 3, gate OK) |
| 4 | Yes (1583 chars) | 4 (2 parents) | — | — | PASS (rank 2, gate OK) |
| 5 | Yes (2379 chars) | 3 (3 parents) | — | — | PASS (rank 1, gate OK) |
| 6 | Yes (2594 chars) | 4 (3 parents) | — | Table 1.2.1 | PASS (rank 1, gate OK) |
| 7 | Yes (2633 chars) | 5 (4 parents) | — | Table 1.3.1 | PASS (rank 1, gate OK) |
| 8 | Yes (2292 chars) | 4 (4 parents) | Figure 1.5.1 | — | PASS (rank 1, gate OK) |
| 9 | Yes (557 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 10 | Yes (2345 chars) | 4 (4 parents) | — | — | PASS (rank 1, gate OK) |
| 11 | Yes (2999 chars) | 5 (4 parents) | — | — | PASS (rank 1, gate OK) |
| 12 | Yes (2113 chars) | 4 (4 parents) | Figure 2.2.1 | — | PASS (rank 1, gate OK) |
| 13 | Yes (2187 chars) | 6 (6 parents) | Figure 2.3.1 | Table 2.3.1 | PASS (rank 1, gate OK) |
| 14 | Yes (845 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 15 | Yes (2292 chars) | 5 (5 parents) | — | — | PASS (rank 1, gate OK) |
| 16 | Yes (1982 chars) | 4 (4 parents) | Figure 3.2.1 | — | PASS (rank 1, gate OK) |
| 17 | Yes (1960 chars) | 4 (4 parents) | Figure 3.3.1 | — | PASS (rank 1, gate OK) |
| 18 | Yes (1981 chars) | 6 (6 parents) | Figure 3.4.1 | Table 3.5.1 | PASS (rank 1, gate OK) |
| 19 | Yes (1035 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 20 | Yes (2105 chars) | 5 (5 parents) | — | — | PASS (rank 1, gate OK) |
| 21 | Yes (2070 chars) | 4 (4 parents) | Figure 4.1.1 | — | PASS (rank 1, gate OK) |
| 22 | Yes (2352 chars) | 5 (5 parents) | — | Table 4.4.1 | PASS (rank 1, gate OK) |
| 23 | Yes (858 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 24 | Yes (2094 chars) | 4 (3 parents) | — | — | PASS (rank 1, gate OK) |
| 25 | Yes (1971 chars) | 5 (5 parents) | Figure 5.2.1 | Table 5.3.1 | PASS (rank 1, gate OK) |
| 26 | Yes (2581 chars) | 5 (5 parents) | — | Table 5.3.2 | PASS (rank 1, gate OK) |
| 27 | Yes (1264 chars) | 4 (4 parents) | Figure 5.3.1, Figure 5.5.1 | — | PASS (rank 1, gate OK) |
| 28 | Yes (1132 chars) | 2 (2 parents) | — | Table 5.5.1 | PASS (rank 1, gate OK) |
| 29 | Yes (1569 chars) | 3 (3 parents) | Figure 6.1.1 | — | PASS (rank 1, gate OK) |
| 30 | Yes (2616 chars) | 6 (6 parents) | — | Table 6.1.1 | PASS (rank 1, gate OK) |
| 31 | Yes (2590 chars) | 5 (5 parents) | — | Table 6.2.1 | PASS (rank 1, gate OK) |
| 32 | Yes (491 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 33 | Yes (1880 chars) | 4 (4 parents) | Figure 7.1.1 | — | PASS (rank 1, gate OK) |
| 34 | Yes (2201 chars) | 4 (4 parents) | Figure 7.1.2 | — | PASS (rank 1, gate OK) |
| 35 | Yes (2609 chars) | 3 (3 parents) | — | Table 7.2.1 | PASS (rank 1, gate OK) |
| 36 | Yes (1521 chars) | 4 (4 parents) | Figure 7.3.1 | Table 7.3.1 | PASS (rank 1, gate OK) |
| 37 | Yes (691 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 38 | Yes (2141 chars) | 3 (2 parents) | — | — | PASS (rank 1, gate OK) |
| 39 | Yes (1138 chars) | 3 (3 parents) | Figure 8.1.1, Figure 8.2.1 | — | PASS (rank 1, gate OK) |
| 40 | Yes (2665 chars) | 4 (4 parents) | — | Table 8.2.1 | PASS (rank 1, gate OK) |
| 41 | Yes (2567 chars) | 3 (2 parents) | — | — | PASS (rank 1, gate OK) |
| 42 | Yes (394 chars) | 1 (1 parents) | — | — | PASS (rank 1, gate OK) |
| 43 | Yes (1849 chars) | 4 (4 parents) | Figure 9.1.1 | — | PASS (rank 1, gate OK) |
| 44 | Yes (2887 chars) | 6 (5 parents) | — | — | PASS (rank 1, gate OK) |
| 45 | Yes (2350 chars) | 4 (4 parents) | Figure 9.3.1 | — | PASS (rank 1, gate OK) |
| 46 | Yes (1954 chars) | 3 (3 parents) | — | Table 9.3.1 | PASS (rank 1, gate OK) |
| 47 | Yes (1553 chars) | 4 (4 parents) | — | Table A.1.1 | PASS (rank 1, gate OK) |
| 48 | Yes (2150 chars) | 3 (3 parents) | — | — | PASS (rank 1, gate OK) |

**Summary:** 48/48 pages extracted (`0` missing), 162 complete parent records, 177 searchable chunks/vectors (`0` duplicates), 18/18 figures, 15/15 tables, **48/48 pages retrieved in top-5 and accepted by the evidence gate**.

---

## 3. Measured Performance Metrics (Strictly Separated by Mode)

### A. Offline / Mocked Backend Suite (`pytest`) & Frontend Production Build
- **Backend `pytest -q -p no:cacheprovider` (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`):** **216 passed, 11 skipped, 0 failed** in `62.51 s`.
- **Frontend `npm.cmd run build` (`tsc --noEmit && vite build`):** **PASSED** (`9.32 s`, 2,501 modules).
- **Corpus & Protected File Integrity (`evaluation.phase13_qa integrity`):** `177/177` unique records, exact 384d vectors, documents, metadata, and parent links; **`252/252` protected file hashes unchanged**.

### B. Universal 131-Case 48-Page Book-Wide Retrieval & Coverage Evaluation (Local MiniLM + ChromaDB + Hybrid + Cross-Encoder — 0 Gemini Calls)

| Metric | Measured Result |
|---|---|
| Total evaluation cases | 131 (124 answerable + 7 unsupported) |
| Recall@1 | **87.1%** |
| Recall@3 | **97.6%** |
| Recall@5 | **98.4%** |
| MRR | **0.9200** |
| Parent Evidence Coverage | **121/124 (97.6%)** *(note: `MULTI-1` fixed immediately after this run and verified live)* |
| Figure Retrieval Accuracy | **17/17 (100%)** |
| Table Retrieval Accuracy | **12/12 (100%)** |
| Page-Reference Accuracy | **14/14 (100%)** |
| Comparison / Formula / Greek / Exact Number / Calculation / False Premise | **25/25 (100%)** |
| US→UK Spelling Normalization Accuracy | **4/4 (100%)** |
| Unsupported-Question Local Refusal Accuracy | **7/7 (100%, 0 Gemini calls)** |

### C. Live Gemini API & Real Chrome Frontend Verification

| Case | Endpoint / Surface | HTTP | Latency | Verified Sources | Observed Outcome |
|---|---|---:|---:|---|---|
| `U1` *How does the book explain Bagging versus boosting?* | `/ui/ask` + **Real Chrome UI** | **200** | 9.51 s | `Table 7.2.1` (p. 35), `7.2 Ensemble Methods` (pp. 34–35) | **PASS** — rendered `Table 7.2.1`, `PDF page 35`, `View References`, **0 HTTP 502 / 0 verification errors** |
| `U2` *Explain difference between bagging and boosting.* | `/ui/ask` | **200** | 4.20 s | `Table 7.2.1` (p. 35), `7.2 Ensemble Methods` (pp. 34–35) | **PASS** |
| `U3` *How bagging boosting work?* | `/ui/ask` | **200** | 5.18 s | `Table 7.2.1` (p. 35), `7.2 Ensemble Methods` (p. 35) | **PASS** |
| `U4` *Explain the graph on page 39.* | `POST /ask` | **200** | 3.25 s | `Figure 8.1.1` (p. 39), `Figure 8.2.1` (p. 39) | **PASS** — explains both figures on page 39 with verified citations *(on `/ui/ask`, `decide_intent` politely asks which graph on page 39 since page 39 contains two figures)* |
| `U5` *What is ML?* | `/ui/ask` | **200** | 3.24 s | `1.1 Defining Machine Learning` (p. 5) | **PASS** |
| `U6` *What does ML stand for?* | `/ui/ask` | **200** | 3.56 s | `1.1 Defining Machine Learning` (p. 5) | **PASS** — conditional inference from initials |
| `U7` *What is overfitting and how does regularisation help prevent it?* | `POST /ask` | **200** | 4.47 s | `3.3` (p. 16) + `3.5 Regularisation` (p. 17) | **PASS** — multi-section answer combining both parents |
| `U8` *In Figure 2.3.1, how do learning rates η = 0.1 and η = 0.6 behave?* | `POST /ask` | **200** | 2.24 s | `Figure 2.3.1` (p. 13) | **PASS** |
| `U9` *What is machine language?* | `POST /ask` | **200** | 0.46 s | `[]` | **PASS** — locally blocked (0 Gemini calls), never confused with machine learning |
| `Q1`–`Q20` Complete Assessment Benchmark | `POST /ask` + Chrome (`Q11`, `Q14`, `Q16`) | **200** | 0.31–3.10 s | All verified | **20 / 20 PASS** |

---

## 4. Honest Remaining Limitations

1. **Highly abstract paraphrases with zero shared vocabulary (`P05-B`):** Queries that replace all textbook keywords (e.g., *"How does data-driven learning differ from explicit programming rules?"* without mentioning *machine learning* or *algorithm*) can rank adjacent Chapter 1 pages ahead of PDF page 5 under the existing frozen MiniLM embeddings; `/ui/ask`'s Gemini intent normalization mitigates this for conversational users.
2. **Multi-figure pages on `/ui/ask` (`U4`):** Because PDF page 39 contains two figures (`Figure 8.1.1` and `Figure 8.2.1`), `/ui/ask`'s conversational intent router may ask a clarifying question (*"Which graph on page 39 are you referring to?"*), while `POST /ask` directly explains both figures on page 39.
3. **Chapter-summary meta-queries (`P42-A`):** Asking generically for *"Chapter 8 neural networks summary"* can pull Chapter 8 body pages (pp. 38, 41) rather than the bullet summary on p. 42 unless page 42 is named.
4. **Token usage telemetry:** The existing `GeminiClient` wrapper tracks wall-clock latency (`gemini_ms`) and status codes rather than storing per-request `usage_metadata` token counts; token usage is therefore not estimated here.

---

## 5. Option A Upgrade: Natural Gemini Suggested Questions & Same+Extra Chunk Follow-Up Context

**Date:** 10 December 2026 (Asia/Dhaka)  
**Files Changed:** `backend/app/answer_generator.py`, `backend/app/book_followups.py`, `backend/ui_api.py`, `frontend/src/api.ts`, `backend/tests/test_followup_context_and_suggestions.py`

### Changes Implemented
- **Natural Gemini-Generated Suggested Questions (0 Extra API Calls):** Added optional `suggested_questions: list[ExcerptSuggestion]` (max 3) inside `ExcerptAnswer`, prompted only when `conversation is not None` (companion UI), and strictly validated by `extract_verified_suggestions()` (valid cited `source_id`, ends with `?`, 8–160 chars, no generic fluff, no duplicates/repeats). `book_followups.py` maps verified suggestions to `source_index` and automatically falls back to deterministic templates for 0-Gemini calculator/table answers or empty suggestion output. `POST /ask` remains strictly `{"answer", "sources"}`.
- **Same Chunks + Extra Chunks + Old Chat Follow-Up Merging:** Added `prior_parent_ids_for(context, parents)` in `backend/ui_api.py` covering text, formula, table, figure, and worked-example parents (plus optional `sources` forwarding in `LocalTurn` and `frontend/src/api.ts`). When `decision.context_turn` marks a follow-up as related, `GroundedAnswerGenerator.answer()` runs fresh retrieval + the strict evidence gate first (`extra chunks`), then merges up to 2 deduplicated verified `prior_parent_ids` (`same chunks`, max 5 parents total) alongside the 5-turn chat context (`old chat`). Unrelated topics (`context_turn = None`) inherit zero prior parents, and prior parents never bypass the evidence gate.

### Verification Results (Separated by Mode)
1. **Offline Backend Suite (`pytest -q -p no:cacheprovider`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`):** **222 passed, 11 skipped, 0 failed** in `63.04 s` (including 6 new multi-scenario tests in `test_followup_context_and_suggestions.py`).
2. **Frontend Production Build (`npm.cmd run build`):** **PASSED** (`10.64 s`, 2,501 modules).
3. **Integrity (`evaluation.phase13_qa integrity`):** `177/177` exact vectors/records/metadata/parent links; **`252/252` protected file hashes unchanged**.
4. **Live Multi-Turn API Verification (`/ui/ask` + `POST /ask` — 7/7 PASS):**
   - `T1` `"What is Bagging?"` → HTTP 200 (`3.80 s`), natural suggestions: `["What is a bootstrap sample?", "What is a random forest?"]` (valid `source_index: 0`).
   - `T2` `"How does it work?"` → HTTP 200 (`3.19 s`), grounded answer + natural suggestion `["What is a random forest in the context of bagged ensembles?"]`.
   - `T3` `"Why does it reduce variance?"` → HTTP 200 (`3.31 s`), grounded answer + 3 natural suggestions (`bootstrap sample`, `out-of-bag examples`, `random forest`).
   - `T4` `"What is the capital of Japan?"` (after 3 Bagging turns) → HTTP 200 (`1.75 s`), `insufficient: true`, `sources: []`, `suggested_questions: []` (0 context leakage).
   - `F1` `"What is the gradient descent update formula?"` → HTTP 200 (`2.80 s`), `2.3 Optimisation` (p. 13, `formula`), natural suggestion `["What is gradient descent defined as?"]`.
   - `F2` `"How does the learning rate affect it?"` → HTTP 200 (`3.92 s`), cites `2.3 Optimisation` (p. 13, `text`) + `Figure 2.3.1` (p. 13, `figure`).
   - `POST /ask` `"What is Bagging?"` → HTTP 200 (`1.92 s`), exact keys `["answer", "sources"]`.
5. **Live Chrome Frontend Verification (`http://127.0.0.1:5173/`):**
   - Submitted `"What is Bagging?"` → natural suggestion chips `["What is a bootstrap sample?", "What is a random forest?"]` rendered cleanly → clicked `"What is a bootstrap sample?"` → submitted and rendered grounded follow-up answer with verified citations and **0 console/network errors**.
- **Git / Deployment Status:** Local only — **not committed, not pushed, not deployed** (awaiting explicit user approval).
