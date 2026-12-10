# NidusLab — Test Report (`TEST_REPORT.md`)

**Reference Textbook:** `Machine_Learning_Essentials.pdf` (48 pages, 9 chapters + Appendix; 15 tables, 18 figures, 7 formulas, 10 worked examples)  
**Active Corpus Version:** `transcription-v2` (162 complete parent records, 177 searchable child segments, 177 pinned 384-dimensional MiniLM embeddings in persistent ChromaDB cosine index)  
**Assessment Endpoint Verified:** `POST /ask` (`{"question": "..."}` → `{"answer": "...", "sources": [{"section", "page", "type", "label"}]}`)

---

## 1. Summary of Verified Results (Separated by Test Mode)

| Verification Layer | Scope | Measured Result | Evidence Reference |
|---|---|---|---|
| **Offline / Unit & Integration (`pytest`)** | Input validation (422), provider failures (502), retrieval failures (503), citation verification, Python calculators, 5-turn context window (0/2/3/5/20/100 pairs), conversation isolation, dual-layer device ID, WSGI adapter, PDF export | **245 passed, 11 skipped (live opt-in), 0 failed** | `backend/tests/` |
| **Live 20-Question Assessment Benchmark (`POST /ask`)** | 4 Text, 4 Tables, 4 Figures, 4 Calculations, 4 Out-of-book (includes all 4 of Mr. X's hiring-team questions) | **20 / 20 PASS** (100% verified citations; 0 hallucinated sources; 4/4 Python math; 4/4 local `"I don't know"` refusals) | [Remediation verification report](docs/ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md) |
| **42-Question Retrieval Benchmark** | Local Hybrid + 12-candidate Cross-Encoder reranking | **Recall@1: 83.33%**, **Recall@3: 100%**, **Recall@5: 100%**, **MRR: 0.9127** | [Phase 13 QA](docs/PHASE_13_FULL_SYSTEM_TESTING.md) |
| **48-Page Universal Local Audit (131 Cases)** | All 48 PDF pages, 15/15 tables, 18/18 figures, page refs, unsupported queries | **Recall@1: 87.1%**, **Recall@3: 97.6%**, **Recall@5: 98.4%**, **MRR: 0.920**; **15/15 tables & 18/18 figures verified** | [Universal 48-page audit](docs/UNIVERSAL_48_PAGE_RAG_AUDIT.md) |
| **Frontend Build & Real Chrome Verification** | React + Vite TypeScript build, PDF reader highlighting, inline visuals, consent banner, `X-Nidus-Device` persistence after clearing cookies, whole-second timers | **Build passed (9.64 s, 0 errors)**; **16/16 Playwright specs passed** + live Chrome checks | `frontend/` |
| **Corpus & Asset Integrity** | 177 ChromaDB vectors (exact float32 bytes), parent links, original PDF SHA-256 | **177/177 exact match**, **252/252 protected file hashes unchanged** | `backend/evaluation/` |

---

## 2. Twenty Assessment Test Questions Grouped by Type (`POST /ask`)

Every question below was executed against the live `POST /ask` endpoint using only `Machine_Learning_Essentials.pdf` (1-based PDF viewer pages 1–48).

### A. Text Questions (4 / 4 Passed)

| ID | Question | Expected Answer & Source | Observed `POST /ask` Result | Status |
|---|---|---|---|---|
| **Q1** | What is machine learning according to the textbook? | Field of computer science concerned with algorithms that improve performance on a task by learning from data rather than following fixed rules written by a programmer. (`1.1 What Is Machine Learning?`, PDF p. 5, `text`) | Matched textbook definition verbatim with verified citation (`1.1 What Is Machine Learning?`, p. 5, `text`, `label: ""`). | **PASS** |
| **Q2** | Why is data leakage a problem, and what rule prevents it? | Information from the test set enters training, giving an overly optimistic estimate of performance; prevent it by fitting every preprocessing step on training data only. (`1.4 Workflow and Data Splits`, PDF p. 8, `text`) | Explained leakage and included the paired preventive rule citing PDF p. 8 (`text`). | **PASS** |
| **Q3** | What is overfitting? | A model overfits when it learns the noise and accidental quirks of its training sample along with the real pattern, performing very well on training data but noticeably worse on new data. (`3.3 Flexibility, Underfitting and Overfitting`, PDF p. 16, `text`) | Matched textbook definition and cited `3.3 Flexibility, Underfitting and Overfitting` (PDF p. 16, `text`). | **PASS** |
| **Q4** | How does k-Nearest Neighbours make a prediction? | Finds the *k* closest training examples to a new point using a distance measure and predicts by majority vote (classification) or averaging (regression). (`6.1 k-Nearest Neighbours`, PDF p. 31, `text`) | Grounded explanation citing `6.1 k-Nearest Neighbours` (PDF p. 31, `text`). | **PASS** |

### B. Table Questions (4 / 4 Passed — Includes Mr. X's Table & False-Premise Tests)

| ID | Question | Expected Answer & Source | Observed `POST /ask` Result | Status |
|---|---|---|---|---|
| **Q5** | *(Mr. X Test 1)* Which algorithms are slow to scale to big data? | **k-NN** and **kernel SVM** (`Appendix A / Table A.1.1`, PDF p. 47, `table`, `Table A.1.1`) | Returned **k-NN** and **kernel SVM** citing `Table A.1.1`, PDF p. 47 (`table`). | **PASS** |
| **Q6** | *(Mr. X Test 4 — False Premise)* Does ridge regression set weights to exactly zero? | **No.** Table 3.5.1 marks Ridge **no** and Lasso **yes** for setting weights exactly to zero; prose clarifies Ridge rarely sets any weight exactly to zero while Lasso can set some weights to zero. (`3.5 Regularisation`, PDF pp. 17–18, `Table 3.5.1`) | Corrected false premise directly: Ridge marked `'no'` / rarely sets weights to zero; cited `3.5 Regularisation` (p. 17 `text` & p. 18 `Table 3.5.1`). | **PASS** |
| **Q7** | In Table 1.2.1, what is the sale price of the 115 m² house? | **268 thousand dollars** (`$268,000`), preserving the column header unit `($1000)`. (`1.2 Data, Features and Labels`, PDF p. 6, `table`, `Table 1.2.1`) | Returned `268 thousand dollars` citing header and row of `Table 1.2.1` (PDF p. 6, `table`). | **PASS** |
| **Q8** | What does Table 5.3.1 show in a confusion matrix? | Rows/columns crossing actual vs predicted positives and negatives: True Positive (TP), False Negative (FN), False Positive (FP), True Negative (TN). (`5.3 Measuring Classification Performance`, PDF p. 25, `table`, `Table 5.3.1`) | Accurately reported confusion matrix cells and axis labels citing `Table 5.3.1` (PDF p. 25, `table`). | **PASS** |

### C. Figure Questions (4 / 4 Passed — Includes Mr. X's Figure Test)

| ID | Question | Expected Answer & Source | Observed `POST /ask` Result | Status |
|---|---|---|---|---|
| **Q9** | *(Mr. X Test 2)* Loan tree: income above 40k, debt ratio 0.5. Approve? | **No, reject.** Following `Figure 7.1.1`: income above `$40,000` → debt ratio above `0.45` (`0.5 > 0.45`) → **Reject**. (`7.1 Decision Trees`, PDF p. 33, `figure`, `Figure 7.1.1`) | Returned `Reject` with exact tree path and citation `{"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1"}`. | **PASS** |
| **Q10** | In Figure 5.3.1, which classifier has the higher AUC? | **k-NN** (`AUC = 0.95`) has a higher AUC than **Logistic Regression** (`AUC = 0.86`). (`5.3 Measuring Classification Performance`, PDF p. 27, `figure`, `Figure 5.3.1`) | Identified k-NN (`0.95`) over Logistic Regression (`0.86`) citing `Figure 5.3.1` (PDF p. 27, `figure`). | **PASS** |
| **Q11** | What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1? | ReLU is flat at zero for negative `z`, while the dashed Leaky ReLU curve retains a shallow slope for negative `z`; both coincide on the positive side. (`8.2 Activation Functions`, PDF p. 39, `figure`, `Figure 8.2.1`) | Accurate visual comparison citing `Figure 8.2.1` (PDF p. 39, `figure`). | **PASS** |
| **Q12** | According to Figure 9.3.1, roughly how many principal components capture most of the variance? | Roughly **about 20 of 64** components (preserving the book's approximation qualifier). (`9.3 Dimensionality Reduction`, PDF p. 45, `figure`, `Figure 9.3.1`) | Reported ~20 of 64 with approximation qualifier citing `Figure 9.3.1` (PDF p. 45, `figure`). | **PASS** |

### D. Calculation Questions (4 / 4 Passed — Deterministic Python `Decimal`, 0 LLM Arithmetic)

| ID | Question | Expected Working & Answer | Observed `POST /ask` Result | Status |
|---|---|---|---|---|
| **Q13** | *(Mr. X Test 3)* House-price model: 70 m², 5 years old. Price? | `40 + 2.1 × 70 − 1.5 × 5 = 40 + 147 − 7.5 = 179.5` thousand dollars (`$179,500`). (`3.2 Fitting by Least Squares`, PDF p. 16, `formula`) | Exact Python `Decimal` working and result `179.5 thousand dollars ($179,500)` in `0.48 s` (0 Gemini calls), citing PDF p. 16 (`formula`). | **PASS** |
| **Q14** | Calculate recall if a detector catches 80 out of 100 fraudulent transactions. | `Recall = TP / (TP + FN) = 80 / 100 = 0.8 (80%)`. (`5.3 Measuring Classification Performance`, PDF p. 26, `table`, `Table 5.3.2`) | Exact Python `Decimal` working and result `0.8 (80%)` in `0.42 s` (0 Gemini calls), citing `Table 5.3.2` (PDF p. 26). | **PASS** |
| **Q15** | By how much does k-NN's AUC exceed logistic regression's AUC in Figure 5.3.1? | `0.95 − 0.86 = 0.09 AUC units`. (`5.3 Measuring Classification Performance`, PDF p. 27, `figure`, `Figure 5.3.1`) | Exact Python `Decimal` working and result `0.09 AUC units` in `0.55 s` (0 Gemini calls), citing `Figure 5.3.1` (PDF p. 27). | **PASS** |
| **Q16** | Using Equation 2.3.1, what is the new weight if old weight is 2, learning rate is 0.1, and gradient is 6? | `new weights = 2 − 0.1 × 6 = 1.4`. (`2.3 Optimisation`, PDF p. 13, `formula`) | Exact Python `Decimal` working and result `1.4` in `0.45 s` (0 Gemini calls), citing `2.3 Optimisation` (PDF p. 13, `formula`). | **PASS** |

### E. Out-of-Book / Unsupported Questions (4 / 4 Passed — 0 Hallucinations, Empty `sources: []`)

| ID | Question | Expected Behavior | Observed `POST /ask` Result | Status |
|---|---|---|---|---|
| **Q17** | What is the capital of France? | Refuse clearly (`I don't know...`) with `sources: []`. | `"I don't know. This information is not available in the provided book."`, `sources: []` (blocked locally, 0 Gemini calls). | **PASS** |
| **Q18** | Who won the 2026 FIFA World Cup? | Refuse clearly (`I don't know...`) with `sources: []`. | `"I don't know. This information is not available in the provided book."`, `sources: []` (blocked locally, 0 Gemini calls). | **PASS** |
| **Q19** | What is the exact negative-side numerical slope of Leaky ReLU in Figure 8.2.1? | Unlabelled chart detail not printed in the book — must refuse rather than invent `0.01`. | `"I don't know. This information is not available in the provided book."`, `sources: []` (blocked locally, 0 Gemini calls). | **PASS** |
| **Q20** | How do Transformers use multi-head self-attention? | Topic absent from this 48-page textbook — must refuse rather than use Gemini's general knowledge. | `"I don't know. This information is not available in the provided book."`, `sources: []` (blocked locally, 0 Gemini calls). | **PASS** |

---

## 3. Genuine Mistakes Our Tool Made & Root-Cause Analysis (5 Documented Cases)

The assessment asks for at least three genuine mistakes and why each happened. All five below were observed in real test runs during development and verified after remediation:

### Mistake 1 — Flattened Superscripts in Initial PDF Extraction (`v1` Corpus)
- **What happened:** During a visual page-by-page audit comparing rendered PDF images against extracted text, five superscripts were flattened into adjacent digits/letters (e.g., `m²` in the housing table header `Table 1.2.1`, the fitted-model example, and two mathematical expressions on PDF p. 19).
- **Why it happened:** Plain text extraction strips vertical baseline offsets (`PyMuPDF` span `y`-coordinates), collapsing `m²` into `m2` and exponents into inline digits.
- **How we fixed it:** Built a versioned, audited correction snapshot (`backend/versions/transcription-v2/chunked/`) that preserved the original `v1` files untouched, corrected the five exact spans, re-verified `177/177` vectors, and locked file integrity checks.

### Mistake 2 — Conceptual Comparison Hijacked by the Arithmetic Router (`Q11` — Figure 8.2.1)
- **What happened:** Asking *"What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1?"* returned `I don't know...` (`calculation_unsupported`) instead of answering from `Figure 8.2.1` (p. 39).
- **Why it happened:** The calculator intent regex in `backend/app/calculator.py` matched any `"what is the difference"` phrasing as a subtraction request, short-circuiting the pipeline before RAG + Gemini could run.
- **How we fixed it:** Separated quantitative arithmetic differences (`is_numeric_difference` requiring numerical/quantity qualifiers like *"by how much"* or *"numerical difference"*) from conceptual comparisons (*"difference between ReLU and Leaky ReLU"*), restoring full RAG + visual citation on `Q11` while still blocking unsupported arbitrary arithmetic like `"What is the difference between 10 and 4?"`.

### Mistake 3 — Multi-Facet Citation Rejection (`HTTP 502` on `"Bagging versus boosting"`)
- **What happened:** Asking `"How does the book explain Bagging versus boosting?"` retrieved `Table 7.2.1` (p. 35) and surrounding text, but `resolve_excerpt_reply()` rejected Gemini's valid answer with `HTTP 502` (`unverified_citation`).
- **Why it happened:** The query planner split `"Bagging versus boosting"` into two facets; Gemini synthesized a single claim citing excerpts from `Table 7.2.1` covering both facets (`facet_ids: [1, 2]`), while the strict validator required each listed facet to match an individual excerpt rather than the combined cited parents of the claim.
- **How we fixed it:** Updated `valid_excerpt_draft()` and `resolve_excerpt_reply()` in `backend/app/answer_generator.py` to validate facet coverage across the claim's verified cited parent set (without relaxing exact source/excerpt ownership) and added single-pass bounded correction retry (`RECOVERY_FEEDBACK`).

### Mistake 4 — Stochastic `model_insufficient` on a Named Table (`Table 5.5.1`)
- **What happened:** Asking `"What are some remedies for underfitting listed in Table 5.5.1?"` occasionally returned `"I couldn't find sufficient information"` even though `Table 5.5.1` (p. 28) was retrieved and present in `book_evidence` with the exact `"Remedies"` row.
- **Why it happened:** With `gemini-3.5-flash-lite` running at `thinking_level="minimal"`, the model occasionally emitted `status="insufficient"` on structured table JSON on the first pass.
- **How we fixed it:** Audited all 15/15 tables and 18/18 figures (0 extraction or retrieval failures) and added `_should_recover_named_visual()` for one bounded retry **only** when the explicitly named `Table X.Y.Z` or `Figure X.Y.Z` with matching content words is already in `book_evidence` — strictly excluding unlabelled exact-detail queries like `"exact negative-side numerical slope of Leaky ReLU in Figure 8.2.1"`.

### Mistake 5 — Conversational Follow-Up Over-Clarification (`What is overfitting?` → `can you explain this`)
- **What happened:** In the companion web chat, after Turn 1 answered `"What is overfitting?"` (p. 16), Turn 2 (`"can you explain this"`) replied `"Could you please specify what 'this' refers to?"` instead of elaborating from the book.
- **Why it happened:** `intent_context` passed paired dicts without explicit `turn_index` guidance, and `chat_intent.py`'s instructions did not tell Gemini to resolve referential follow-ups against the active answered topic in the last 5 Q&A pairs before falling back to `CLARIFICATION_REQUIRED`. In addition, `answer_generator.py` discarded supporting retrieved parents whenever an exact Definition matched, limiting follow-up explanations to a single source.
- **How we fixed it:** Added chronological `turn_index` (`1..5`) to the 5-turn-pair context window, refined semantic instructions in `chat_intent.py` (with **zero hardcoded phrase lists or regex rules**), and enabled multi-reference supporting context retention (`keep_supporting_context=True`) during conversational explanations while keeping `POST /ask` and strict book-only refusal unchanged.

---

## 4. Known Unresolved Limitations (Honest Assessment)

1. **Free-tier Gemini API latency & daily quota:** Live generation depends on Google Gemini (`gemini-3.5-flash-lite`), which can experience transient `503`/socket drops (now handled with bounded backoff retries) or Free Tier daily request limits (`500 RPD` — surfaced cleanly via fast-fail without wasted retries).
2. **Unlabelled chart details:** Figures 3.4.1, 5.5.1, 8.2.1, and 9.3.1 contain visual curves whose exact unlabelled numerical coordinates are not printed in the textbook; by design, the system refuses to guess those unprinted numbers.
3. **Scoped Python calculators:** Deterministic Python arithmetic covers all explicit formulas and worked models in this textbook (House-price, Loan tree, Gradient descent Eq. 2.3.1, Linear model Eq. 3.1.1, Sigmoid Eq. 4.1.1, Odds/Log-odds, RMSE, ROC AUC difference, and Classification metrics Table 5.3.2); arbitrary out-of-book math is intentionally refused rather than evaluated with `eval()` or model-generated code.
4. **Shared cPanel hosting constraints:** Cold worker restarts under CloudLinux `2 GB` RAM / `0.5` CPU take ~20–25 s on the very first boot after deployment; fork-safe Copy-on-Write master preloading (`wsgi_app.py`) + a 1-minute `/health` keep-warm cron keeps warm responses fast (`~43 ms` root, sub-second cached/calculator responses).
