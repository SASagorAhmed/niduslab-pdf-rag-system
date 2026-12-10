# Project status

**Current milestone** · Phase 13 Full System Testing and Quality Assurance completed, awaiting approval.
**Next pending milestone** · Phase 14 remains pending explicit instruction.
**Last approved development milestone** · Phase 12 React frontend and PDF viewer, explicitly approved by the user. The Source Evidence Highlighting enhancement was approved separately on 9 December 2026.

**Separately requested milestone** · [Permanent anonymous chat history](docs/PHASE_PERMANENT_CHAT_HISTORY.md) implemented in Aiven MySQL and the local application, awaiting approval.

**Chat history follow-up** · [Management, exports, and privacy controls](docs/PHASE_CHAT_MANAGEMENT_EXPORT.md) implemented and verified, awaiting approval.

**Bonus feature** · [Contextual book figures and tables](docs/PHASE_CONTEXTUAL_BOOK_VISUALS.md) implemented and locally verified, awaiting approval.

**Conversation enhancement** · [Conversational intelligence and context-aware book search](docs/PHASE_CONVERSATIONAL_CONTEXT.md) implemented under explicit authorization, awaiting final approval.

**Strict book-only routing** · [Gemini intent routing and verified answers](docs/PHASE_STRICT_BOOK_INTENT.md) implemented, awaiting final approval.

**Contextual reasoning** · [Multi-turn follow-ups and user-provided variables](docs/PHASE_CONTEXTUAL_REASONING.md) implemented and verified, awaiting approval.

**Table verification** · [All 15 textbook tables](TABLE_VERIFICATION_REPORT.md) audited and targeted fixes verified, awaiting approval.

## Phase register

| Phase | Document | Status |
|---|---|---|
| 1 | [Architecture](docs/PHASE_01_ARCHITECTURE.md) | Completed and approved |
| 2 | [Backend setup](docs/PHASE_02_BACKEND_SETUP.md) | Completed and approved |
| 3 | [PDF extraction](docs/PHASE_03_PDF_EXTRACTION.md) | Completed and approved |
| 4 | [Figure verification](docs/PHASE_04_FIGURE_VERIFICATION.md) | Completed and approved |
| 5 | [Chunking](docs/PHASE_05_CHUNKING.md) | Completed and approved, including the later transcription-v2 correction |
| 6 | [Embeddings](docs/PHASE_06_EMBEDDINGS.md) | Completed and approved |
| 7 | [ChromaDB](docs/PHASE_07_CHROMADB.md) | Completed and approved |
| 8 | [Retrieval](docs/PHASE_08_RETRIEVAL.md) | Completed and approved |
| 8.1 | [Retrieval improvement](docs/PHASE_08_1_RETRIEVAL_IMPROVEMENT.md) | Completed and approved |
| 8.2 | [Evidence validation](docs/PHASE_08_2_EVIDENCE_VALIDATION.md) | Completed and approved |
| 9 | [Gemini integration](docs/PHASE_09_GEMINI_INTEGRATION.md) | Completed and approved |
| 10 | [Python calculator](docs/PHASE_10_PYTHON_CALCULATOR.md) | Completed and approved |
| 11 | [FastAPI question API](docs/PHASE_11_FASTAPI_API.md) | Completed and approved |
| 12 | [React frontend and PDF viewer](docs/PHASE_12_FRONTEND_PDF_VIEWER.md) | Completed. User approval recorded above. |
| 13 | [Full System Testing and Quality Assurance](docs/PHASE_13_FULL_SYSTEM_TESTING.md) | Completed, awaiting approval |

## Latest tests

- Textbook table audit. All 15 tables passed visual and browser verification. The local answer audit passed 30 exact cell checks, and the backend suite passed 155 tests. [Table verification report](TABLE_VERIFICATION_REPORT.md).

- Contextual reasoning. **154 offline backend tests**, **12 browser tests**, and **2 Aiven replay checks** passed. Live probes verified the changed house price, scalar update, learning-rate explanation and loan path. [Contextual reasoning report](docs/PHASE_CONTEXTUAL_REASONING.md#testing-methodology-and-actual-test-results).

- Dynamic answer formatting. The browser suite returned 12 passed and 3 opt-in skips, and the focused check verified both concise and structured book answers. [Strict-book phase report](docs/PHASE_STRICT_BOOK_INTENT.md#testing-methodology-and-actual-test-results).

- Strict book-only intent routing. Offline backend **147 passed**, historical live Gemini **4 passed**, and Aiven integration **5 passed**. The live earthquake probe produced the exact fallback with empty sources. [Intent and regression results](docs/PHASE_STRICT_BOOK_INTENT.md#testing-methodology-and-actual-test-results).

- Context-aware saved chats. Verified clarification across Aiven restore, a four-prior-pair limit, and a live grounded gradient-descent follow-up. [Conversation regression results](docs/PHASE_CONVERSATIONAL_CONTEXT.md#testing-methodology-and-actual-test-results).

- Contextual visuals. Verified all 18 figure crops and all 15 structured table outputs. The two focused browser cases and the 135-test offline backend run passed. [Verification](docs/PHASE_CONTEXTUAL_BOOK_VISUALS.md#testing-methodology-and-actual-test-results).

- Chat history management and export. Four live Aiven cases and 133 offline backend tests passed. The owner-scoped clear and PDF case passed again after the final fixes. [Follow-up verification](docs/PHASE_CHAT_MANAGEMENT_EXPORT.md#testing-methodology-and-actual-test-results).

- Permanent anonymous chat history. Three real-Aiven integration tests passed, including the local calculator with saved citations. The five-table migration replayed successfully and all test rows were removed. [Chat history verification](docs/PHASE_PERMANENT_CHAT_HISTORY.md#testing-methodology-and-actual-test-results).

- Bare abbreviation normalization passed the focused suite (23 tests) and a live Gemini check citing PDF page 5.

- Phase 13 UI follow-up. Added cited book passages, related topics, suggested questions and bounded query spelling recovery. Offline backend and focused browser checks passed. Phase 13 remains awaiting approval.

- Phase 13 adaptive RAG verification. 124 offline tests passed, with four live opt-ins skipped. The three joint probes answered with complete citations. The contour and Softmax cases passed on follow-up. The combined gradient prompt still encountered a provider timeout. [Implementation and test evidence](docs/PHASE_13_FULL_SYSTEM_TESTING.md#authorized-adaptive-rag-improvements).

- Phase 13 QA. **109 backend offline tests and 8 browser tests passed**. The live sample returned 14 of 16 supported answers on the first pass and blocked all four unsupported prompts locally. The contour-plot citation failure persisted on retry. [Phase 13 report](docs/PHASE_13_FULL_SYSTEM_TESTING.md).

- Phase 12. **5 browser tests passed**, including the real local FastAPI calculator. TypeScript and the Vite production build passed. All 234 protected backend file hashes remained stable. [Frontend results](docs/PHASE_12_FRONTEND_PDF_VIEWER.md).

- Phase 11 full offline regression. **109 passed, 4 opt-in tests skipped**. The separate live run passed **4/4**, including three API requests and one SDK smoke test. Verified Uvicorn health, Swagger and the calculation response. [Phase 11 evidence and limitations](docs/PHASE_11_FASTAPI_API.md).

- Phase 10 offline suite. **81 passed, 1 live Gemini test skipped**. W01 and P09 passed under both retrieval strategies, and all eight unsupported case-strategy checks were blocked. [Calculator evaluation](backend/evaluation/calculator_report.json).

- Phase 9 final regression. **53 offline tests passed**, including 18 mocked generator cases. The opt-in smoke test was skipped in the offline suite. The separate 78-question live run and retries returned **40/42** answerable results and blocked **36/36** unsupported locally. All 43 emitted citations matched the active corpus and PDF page labels. Unanswered arithmetic cases and the P07 wording qualification are recorded in the [combined audit](backend/evaluation/gemini_final_regression_audit.json).

- Phase 9 qualification follow-up. All three reviewed answers passed manual review. The latest targeted suite passed 18 tests. Four unsupported live cases were blocked before Gemini. The other regression cases that initially failed passed on retry.

- Phase 9 offline suite. **47 passed, 1 live test skipped**. The separate enabled Gemini smoke test passed. The 78-question live run and 14-case rerun are linked in the Phase 9 document.

- Documentation verification run, 9 December 2026 (Asia/Dhaka). **35 passed**
  in 39.34 seconds. ChromaDB emitted 21 configuration deprecation warnings.
  This is a result for the current checkout and is separate from milestone approval.
- Phase 8.1 approved baseline. **27 passed**. The cross-encoder retrieved the
  designated source in the top five for 42 of 42 in-book questions.
- From backend, the documentation verification command was
  `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`.

## Final verification supplement

- 10 December 2026 (Asia/Dhaka). Backend regression 158 passed and 11 skipped, browser 16 passed, opt-in live integration 7 passed. All four assessment questions passed a focused live rerun. The broader live bank passed 18 of 89, with 68 HTTP 502 responses and three answer-quality failures. Phase 13 remains awaiting approval. [Final verification report](docs/FINAL_VERIFICATION_REPORT.md).
- 10 December 2026 (Asia/Dhaka) — Antigravity live audit & defect remediation. Paced 89-question live audit achieved **41/89** passes (**41/46 = 89.1%** before Free Tier 500 RPD quota exhaustion; **36/36** emitted citations valid) and exposed six defects ([Antigravity live test report](docs/ANTIGRAVITY_FINAL_LIVE_TEST_REPORT.md)). All six defects plus `TB03`/`P07` improvements were fixed in commits `6195819`, `453af38`, and `e619c87`. Post-remediation verification: **172 offline backend pytest passed** (11 skipped), Vite build passed, **16/16 real-backend Playwright passed**, **6/6 live Aiven MySQL passed** (existing rows untouched), **252/252 protected hashes unchanged**, `/ui/ask` local 0-Gemini out-of-book blocking rose from **0/40 to 31/40**, and focused live probes verified `0`-Gemini local paths (`TB02`, `W01`, `P09`, `O05`, `ask-W01`, `ask-O05`) plus `<1.2 s` daily-quota fast-fail (`HTTP 429` Free Tier 500 RPD still exhausted; full live Gemini re-grading awaits quota reset). Deployment remains pending explicit approval. [Remediation verification report](docs/ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md).
- 10 December 2026 (Asia/Dhaka) — Full textbook formula calculator coverage & 20-question benchmark verification (`backend/app/calculator.py`, `backend/app/answer_generator.py`, `backend/ui_api.py`). Confirmed 48/48 PDF pages, 162 complete records (15 tables, 18 figures, 7 formulas, 10 worked examples, 112 text), and 177 vectors intact (no chunk or embedding regeneration required). Expanded deterministic `Decimal` Python calculators with source-bound `classification_metric` (`Table 5.3.2`, p. 26: recall, precision, accuracy, specificity, F1), `gradient_update` (Eq. `2.3.1`, p. 13), `linear_model` (Eq. `3.1.1`, p. 15), `sigmoid` (Eq. `4.1.1`, p. 20), `odds_log_odds` (p. 20), and `rmse` (p. 18); added same-section post-gate formula-parent lookup in `answer_generator.py`; wired `SUPPORTED_CALCULATIONS` into `ui_api.py` 0-Gemini standalone routing; and tightened `DIFFERENCE` so `"which classifier has the higher AUC?"` (`Q10`) routes to RAG + Gemini instead of subtraction. Verified **210 offline backend pytest passed** (11 skipped, 0 failed), **252/252 protected hashes unchanged**, **20/20 live `POST /ask` benchmark questions (`Q1`–`Q20`) passed** (4/4 text, 4/4 table, 4/4 figure, 4/4 deterministic Python math, 4/4 local 0-Gemini unsupported refusals), and live Chrome frontend verified `Q11` (`Figure 8.2.1`, PDF p. 39), `Q14` (`0.8 (80%)` + `Table 5.3.2` p. 26), and `Q16` (`1.4` + p. 13). Awaiting explicit approval before committing/pushing or deploying. [Remediation verification report](docs/ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md).
- 10 December 2026 (Asia/Dhaka) — Universal 48-page RAG audit & pipeline hardening (`backend/app/query_understanding.py`, `backend/app/answer_generator.py`, `backend/ui_api.py`, `frontend/src/api.ts`). Audited all 48 PDF pages (`48/48` extracted, `162` parents, `177` chunks/vectors, `0` duplicates, `48/48` self-probe retrieval in top-5) and resolved six universal defects without hardcoding any chapter/topic or rebuilding embeddings: (1) multi-facet synthesis citation rejection in `resolve_excerpt_reply`/`valid_excerpt_draft` (the exact cause of HTTP 502 on `"How does the book explain Bagging versus boosting?"`), (2) 1-based PDF page-reference witness resolution (`page_witnesses`) + server-owned `pdf_page`/`section` metadata in Gemini evidence (`"Explain the graph on page 39."`), (3) multi-section `direct_parent_evidence` short-circuit & dependent-facet merging (`overfitting + regularisation`), (4) bounded US→UK book-spelling & wrapper `search_variants()`, (5) single-pass bounded verification recovery (`RECOVERY_FEEDBACK`) with full strict revalidation, and (6) accurate failure status logging & non-misleading UI verification error message. Verified **216 offline backend pytest passed** (11 skipped, 0 failed), Vite production build passed, **252/252 protected hashes unchanged**, 131-case 48-page local evaluation (**Recall@1 87.1%, Recall@3 97.6%, Recall@5 98.4%, MRR 0.920, Figures 17/17, Tables 12/12, Page refs 14/14, Unsupported 7/7**), live `POST /ask` & `/ui/ask` showcase checks, and live Chrome UI pass on `"How does the book explain Bagging versus boosting?"` (`Table 7.2.1`, PDF p. 35, 0 HTTP 502s). Awaiting explicit approval before commit, push, or deployment. [Universal 48-page RAG audit](docs/UNIVERSAL_48_PAGE_RAG_AUDIT.md).
- 10 December 2026 (Asia/Dhaka) — Natural Gemini suggested questions & same+extra chunk follow-up context (`backend/app/answer_generator.py`, `backend/app/book_followups.py`, `backend/ui_api.py`, `frontend/src/api.ts`). Added optional `suggested_questions` inside the existing `ExcerptAnswer` response (**0 extra Gemini API calls**), strictly validated against cited server-owned `source_id`s with generic/duplicate filtering and safe fallback to `book_followups.py` for deterministic calculator/table answers, while keeping `POST /ask` strictly `{"answer", "sources"}`. Implemented `prior_parent_ids_for()` and bounded `prior_parent_ids` merging (max 2 prior parents, max 5 total, deduplicated, never bypassing the evidence gate) so related follow-ups combine previous verified text/formula/table/figure/worked-example parents + freshly retrieved chunks + 5-turn chat history, while unrelated topics (`context_turn = None`) inherit zero prior parents. Verified **222 offline backend pytest passed** (11 skipped, 0 failed), Vite build passed (`10.64 s`), **252/252 protected hashes unchanged**, live `/ui/ask` 4-turn Bagging + unrelated Japan isolation + 2-turn Gradient Descent formula sequence + `POST /ask` contract check (**7/7 PASS**), and live Chrome UI natural suggestion rendering + click follow-up (`"What is a bootstrap sample?"`, `"What is a random forest?"`, 0 errors). Not committed, pushed, or deployed; awaiting approval. [Universal 48-page RAG audit](docs/UNIVERSAL_48_PAGE_RAG_AUDIT.md).
- 10 December 2026 (Asia/Dhaka) — Clean database migration from Aiven MySQL to cPanel MySQL (`hpcalumn_niduslabai`, `10.11.19-MariaDB-log`). Updated `backend/app/history_db.py` to support dynamic `DB_NAME` and optional `DB_CA_CERT_PATH` (preserving `SELECT DATABASE()` and UTC `+00:00` session verification), added `backend/database/schema.sql`, updated `backend/.env.example` and `backend/tests/test_history_aiven.py`, and added offline tests in `backend/tests/test_history_db.py`. Applied clean 5-table schema (`anonymous_users`, `conversations`, `messages`, `message_sources`, `message_figures`; all `InnoDB`, `utf8mb4_general_ci`, 4 `ON DELETE CASCADE` FKs, 11 indexes/PKs/uniques) with **zero old Aiven data imported**. Verified **13/13** live CRUD/FK/cascade/isolation/reconnection checks, **6/6** live FastAPI chat-history integration tests (`NIDUS_LIVE_HISTORY=1`), **225** offline backend pytest passes (11 skipped, 0 failed), **252/252** protected hashes unchanged, and final row counts `0` across all 5 tables after removing temporary test rows. Local backend restarted on `hpcalumn_niduslabai`. Not committed, pushed, or deployed; awaiting approval.
- 10 December 2026 (Asia/Dhaka) — cPanel MySQL performance optimization & Light+Dark UI with page loader (`backend/app/history_db.py`, `backend/app/history_api.py`, `frontend/src/App.tsx`, `frontend/src/styles.css`). Added thread-safe persistent MySQL connection pooling (`LifoQueue`), `.env` mtime caching, `readonly=True` commit skipping, and bulk `IN (...)` batching for `message_sources`/`message_figures` in `load_conversation()` and `recent_context()` (zero internal RAG, schema, or API changes), reducing live remote cPanel query time from **`4,227.6 ms` cold → `258.8 ms` pooled read-only (~16× faster)**. Upgraded UI with persistent Light/Dark mode toggle (topbar + Settings), animated page loader, topbar progress bar, sidebar skeleton shimmer, and refined warm editorial terracotta/cream Light + warm charcoal Dark styling (ChatGPT/Antigravity/Cursor style; solid terracotta actions, pill topbar buttons, soft rounded active chat history pill with no left stripe). Verified **225** offline backend pytest passes (11 skipped, 0 failed), Vite production build pass (`8.96 s`), and real Chrome Light/Dark theme + reload persistence + active chat verification (`0` errors). Not committed, pushed, or deployed; awaiting approval.
- 10 December 2026 (Asia/Dhaka) — Production deployment preparation for Vercel + cPanel NVMe (`frontend/vercel.json`, `frontend/.env.example`, `frontend/src/api.ts`, `frontend/src/BookVisual.tsx`, `backend/wsgi_app.py`, `backend/passenger_wsgi.py`, `backend/app/security.py`, `backend/app/config.py`, `backend/app/main.py`, `backend/app/history_api.py`, `backend/app/book_visuals.py`, `backend/ui_api.py`, `backend/requirements.txt`, `backend/.env.example`, `docs/DEPLOYMENT.md`). Added `VITE_API_BASE_URL` environment-driven API/PDF/visual routing with `credentials: 'include'`, Vercel SPA fallback & headers, Passenger WSGI-to-ASGI adapter (`wsgi_app.py` separated from cPanel-managed `passenger_wsgi.py`) with CloudLinux `NPROC` thread caps and full FastAPI lifespan startup/shutdown, optional persistent NVMe storage path overrides (`NIDUS_DATA_ROOT`, `NIDUS_TEMP_DIR`), SHA-256 verified `/reference/Machine_Learning_Essentials.pdf` backend endpoint, explicit `CORS_ALLOWED_ORIGINS` (no wildcards), cross-origin CSRF allowlist & configurable `COOKIE_SAMESITE`, sliding-window per-IP rate limiting, security headers, and sanitized production logging. Verified **233** offline backend pytest passes, live Passenger WSGI checks, and live production deployment on `https://niduslabai.vercel.app` + `https://nidusapi.hpcalumniassociation.com`. [Deployment guide](docs/DEPLOYMENT.md).
- 10 December 2026 (Asia/Dhaka) — Instant first-load & LiteSpeed Copy-on-Write + LRU cache optimization (`backend/app/cache.py`, `backend/app/main.py`, `backend/app/retriever.py`, `backend/app/vector_store.py`, `backend/app/answer_generator.py`, `backend/app/book_visuals.py`, `backend/ui_api.py`, `backend/wsgi_app.py`, `frontend/src/App.tsx`, `frontend/src/MarkdownAnswer.tsx`, `frontend/src/main.tsx`, `frontend/src/api.ts`, `frontend/vite.config.ts`). Deployed live on cPanel (`build: 1`, `ROOT=43 ms`, `595 MB` CoW master preloading verified) and Vercel (`https://niduslabai.vercel.app`).
- 10 December 2026 (Asia/Dhaka) — Antigravity-style live timer, real measured pipeline timeline, and PDF/TXT response-timing export (`backend/ui_api.py`, `backend/app/history_pdf.py`, `backend/app/main.py` `DEPLOY_BUILD = 2`, `frontend/src/api.ts`, `frontend/src/chatExport.ts`, `frontend/src/App.tsx`, `frontend/src/styles.css`). Attached real `perf_counter()` stage timings (`pipeline_trace`: `intent`, `table_lookup`, `embedding`, `retrieval`, `cross_encoder`, `evidence`, `calculator`, `gemini`, `verification`, `cache`, `total_ms` with exclusive ChromaDB duration) to companion UI responses (`POST /ask` contract and MySQL schema unchanged — persisted automatically inside existing `messages.answer_details` JSON). Added live ticking elapsed timer during pending turns, collapsible Antigravity-style timing timeline with proportional duration bars in Light & Dark modes, and "Response timing" summaries in exported PDF and TXT files. Verified **238** offline backend pytest passes (`11` skipped, `0` failed; including `test_chat_pdf_includes_response_timing_when_present` and `test_ui_ask_returns_real_measured_pipeline_trace_and_cached_trace`), Vite production build pass (`10.60 s`), and real Chrome Light & Dark visual verification (`Thought for 595 ms · 6 steps`, `0` errors). Awaiting approval to commit & push Build `2`.

## Outstanding work

- Broader semantic grounding checks remain outstanding.
- Preserve the four figure uncertainty notes for Figures 3.4.1, 5.5.1, 8.2.1
  and 9.3.1. Exact unlabelled chart values cannot be cited as observed facts.
- The API defaults to the existing 12-candidate reranker. Hybrid-only mode remains available and can miss required evidence.
- Full testing and the submission demo remain pending. The local API exposes `GET /health` and `POST /ask`.

Before starting a phase, read this tracker and its prerequisite phase notes.
Record new results in the phase document and [changelog](CHANGELOG.md).
Record approval only after the user explicitly confirms it.
