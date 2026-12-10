# Changelog

Entries are in development order. Historical evidence and earlier reports
are kept alongside later findings.

- **Phase 1** — Inspected the assessment and the reference PDF. Verified the
  four assessment examples and approved the local retrieval architecture.
- **Phase 2** — Set up Python and FastAPI health checks. Pinned a compatible
  Windows Transformers stack after a native dependency failed to load.
- **Phase 3** — Extracted all 48 pages and cataloged 15 tables and 18 figures.
  Recorded typography and layout limitations and verified worked examples.
- **Monorepo migration** — Moved backend code and generated data under
  `backend/`, kept the original sources and 140 extraction files intact, and
  reserved `frontend/` for future work.
- **Phase 4** — Visually reviewed all 18 figures and audited citation metadata.
  Preserved four flags for unlabelled or approximate chart details.
- **Phase 5** — Generated 162 complete records and 177 searchable segments with
  deterministic parent-child links and verified coverage.
- **Phase 6** — Generated all 177 local MiniLM embeddings and reproduced vector
  and reference files byte-for-byte.
- **Phase 7** — Published the persistent Chroma cosine collection and verified
  restart persistence and exact original vector bytes for all 177 records.
- **Controlled transcription-v2 correction** — An independent audit found five
  flattened superscripts. Approved fixes changed three child IDs, preserved
  the original snapshots, and resynchronized vectors and ChromaDB.
- **Phase 8** — Evaluated 38 questions and selected hybrid retrieval as the
  default. The expected parent appeared in the top five for 29 of 30
  answerable questions.
- **Phase 8.1** — Expanded to 62 questions. The optional 12-candidate
  cross-encoder brought the original overfitting definition from rank 80 to
  rank 1. Evidence screening remained a separate decision.
- **Documentation baseline · 9 December 2026** — Added the repository-root
  phase register, lifecycle rules, architecture and AI usage log. Kept Phase
  8.2 pending in the tracker as requested. Verified 35 passing tests with
  pytest's cache provider disabled.

- **Phase 8.2 approved** — Marked evidence validation approved after explicit user confirmation.
- **Phase 9 · 9 December 2026** — Integrated the official Gemini SDK with structured grounded claims and backend-verified citations. Evaluated 78 questions and a 14-case live rerun. Offline suite passed 47 tests and the separately enabled live smoke test passed. Phase 9 awaits user approval.

- **Phase 9 answer qualification follow-up** — Clarified Ridge/Lasso scope, validated approximate percentages against the cited parent, and reran all three flagged answers and critical regressions. All three flagged answers passed manual review. Phase 9 still awaits user approval.

- **Phase 9 final regression** — Re-ran the original 78 questions after approval of the three wording fixes. After paced and targeted retries, 40 of 42 in-book questions returned answers and all 36 unsupported requests were blocked locally. Verified single- and multi-source citations against the corpus and PDF labels. Offline tests passed 53. Phase 9 still awaits final user approval.

- **Phase 9 approval** — The user approved Gemini integration before Phase 10.
- **Phase 10** — Added deterministic Decimal calculations for W01 and P09
  with verified citations. Both passed under hybrid and cross-encoder
  retrieval, and all eight unsupported checks were blocked before Gemini.
  The offline suite passed 81 tests with one live smoke test skipped.
  Phase 10 awaits approval.

- **Phase 10 approval** — The user approved the Python calculator before Phase 11.
- **Phase 11** — Added the exact FastAPI assessment contract, lifespan reuse,
  verified citation projection and sanitized errors. The API uses a temporary
  copy of the persistent index to avoid canonical SQLite maintenance writes.
  The full offline suite passed 109 tests, with four live tests skipped.
  All four opt-in live tests passed separately. Phase 11 awaits approval.

- **Phase 11 approval** — The user approved the FastAPI integration after the index audit.
- **Phase 12** — Added a React research workspace and original PDF reader.
  Verified exact citation navigation, including PDF page 33 and printed page 29.
  Five browser tests passed, including the real calculation through FastAPI.
  The production build passed. Phase 12 awaits approval.

- **Phase 13 QA** — Verified offline backend and browser suites, live Gemini
  diagnostics, four arithmetic cases, source integrity and PDF evidence.
  The live contour-plot citation failure remains open. The 234 protected
  file hashes were stable. QA is complete and awaits user approval.

- **Phase 13 adaptive RAG follow-up** — Added corpus-aware query facets, complete parent selection, server-owned excerpts and bounded provider retries. Verified the managed Windows regex constraint in a disposable installation. Preserved the corpus and assessment contract. The phase awaits user approval.

- **Phase 13 UI follow-up** — Added verified book passages, related topics and suggested questions.
  Added bounded, corpus-aware typo recovery for the companion UI endpoint.
  Kept the assessment API and PDF reference workflow intact.

- **Phase 13 query follow-up** — Verified Gemini-first normalization of bare ML with both the full term and abbreviation in the search query.

- **Permanent anonymous chat history** — Added the five-table Aiven MySQL migration, anonymous browser cookies, verified answer and source persistence, and sidebar controls for restoring, searching, renaming and deleting conversations. Phase approval is pending.

- **Chat history management and exports** — Added dated conversation rows, three-dot actions, deletion confirmations, device-scoped clear-all, and PDF, TXT, JSON, clipboard, and print exports using saved answers and references.

- **Contextual book visuals** — Added original figure crops and complete structured tables next to answers with verified visual citations. Cards open the exact PDF page and retain their links when artwork is unavailable.

- **Conversational intelligence** — Added a five-turn window to saved chats, persistent single-step clarification, verified-reference resolution, and bounded retrieval recovery. Previous assistant prose stays outside book evidence.

- **Strict book-only routing** — Added validated Gemini intent for companion chat, five completed prior turns, persistent clarification, and a two-section verified answer format. Every factual route uses the approved book pipeline.

- **Dynamic answer formatting** — Show concise book answers directly and reserve separate evidence and explanation sections for cases that benefit from them. Compact answers retain their supporting passages under References.

- **Contextual scenario reasoning** — Resolve changed inputs from original user turns and apply the verified house-price formula, scalar gradient update, and loan decision tree using deterministic Python. Preserve the existing citation and history flows.

- **Textbook table verification** — Audited all 15 tables, added exact table lookups and structured answer evidence, and restored the confusion matrix axes in the browser.

- **10 December 2026 — Final verification supplement** — Added exact named-figure evidence selection and a local calculator path resilient to intent-provider failure. Verified 158 offline backend passes, 16 browser passes and 7 opt-in live integration passes. The broader live bank had 18 passes in 89 attempts. The final report records the surviving citation, completeness and table-answer issues. Phase 13 approval remains pending. [Final audit](docs/FINAL_VERIFICATION_REPORT.md).

- **10 December 2026 — Phase 13 Final Verification Defect Remediation** — Completed paced 89-question live audit (**41/89** pass; **41/46** pre-RPD-cap; **36/36** valid citations; [live report](docs/ANTIGRAVITY_FINAL_LIVE_TEST_REPORT.md)) and fixed all six defects plus `TB03`/`P07` improvements in commits `6195819`, `453af38`, and `e619c87`: daily-quota `"per day"` fast-fail & 25 s SDK timeout, 0-Gemini standalone routing on `/ui/ask` (raising local OOB blocking from 0/40 to 31/40), single-parent `direct_parent_evidence` preservation (`T01`/`P03`), demonstrative pronoun inheritance (`P03`), schema `enum`-constrained excerpt IDs with 1-time malformed-JSON retry (`T06`), inflection-aware `Table 3.5.1` witness anchoring (`TB03`), verified `$1000` scaled table-unit validation (`TB07`/`P08`), paired textbook guideline prompting (`T02`), and `imprecise_scope` Lasso wording verification (`P07`). Post-fix checks: **172** offline pytest passed, **16/16** Playwright passed, **6/6** live Aiven passed, **252/252** protected hashes intact, and focused live probes verified local 0-Gemini paths and `<1.2 s` daily-quota fast-fail (Gemini Free Tier 500 RPD re-run awaits quota reset). [Remediation report](docs/ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md).

- **10 December 2026 — Conceptual difference routing & full textbook Python calculator coverage** — Narrowed `calculation_intent()` in `backend/app/calculator.py` so conceptual `"What is the difference between X and Y?"` comparisons (`Q11` Figure 8.2.1, bias vs variance, etc.) and `"which classifier has the higher AUC?"` (`Q10`) route through RAG + Gemini, while adding source-bound deterministic `Decimal` Python calculators for all remaining textbook formulas: `classification_metric` (`Table 5.3.2`, p. 26: recall, precision, accuracy, specificity, F1 — fixing `Q14`), `gradient_update` (Eq. `2.3.1`, p. 13 — fixing `Q16`), `linear_model` (Eq. `3.1.1`, p. 15), `sigmoid` (Eq. `4.1.1`, p. 20), `odds_log_odds` (p. 20), and `rmse` (p. 18). Added same-section post-gate formula-parent lookup in `backend/app/answer_generator.py`, wired `SUPPORTED_CALCULATIONS` into `backend/ui_api.py` standalone routing, and added 38 new regression/safety tests in `backend/tests/test_calculator.py`. Verified **210** offline pytest passes (11 skipped, 0 failed), **252/252** protected hashes & **177/177** ChromaDB vectors intact, **20/20** live `POST /ask` benchmark passes (`Q1`–`Q20`), and live Chrome frontend rendering for `Q11` (`Figure 8.2.1`, PDF p. 39), `Q14` (`Table 5.3.2`, PDF p. 26), and `Q16` (Eq. `2.3.1`, PDF p. 13). Commit, push, and deployment remain pending user authorization. [Remediation report](docs/ANTIGRAVITY_REMEDIATION_VERIFICATION_REPORT.md).

- **10 December 2026 — Universal 48-page RAG audit & pipeline hardening** — Completed 48-page PDF/chunk/retrieval audit (`48/48` pages accessible, `0` duplicates, `252/252` protected hashes intact) and fixed six universal pipeline defects across `backend/app/query_understanding.py`, `backend/app/answer_generator.py`, `backend/ui_api.py`, and `frontend/src/api.ts`: multi-facet synthesis citation validation (`resolve_excerpt_reply`/`valid_excerpt_draft`), 1-based PDF `page_witnesses()` + `pdf_page`/`section` metadata in Gemini evidence, multi-section `direct_parent_evidence` and dependent-facet merging, bounded US→UK book-spelling & wrapper `search_variants()`, single-pass bounded verification recovery (`RECOVERY_FEEDBACK`), and accurate non-misleading verification error messaging. Verified **216** offline backend pytest passes (11 skipped, 0 failed), Vite build pass, 131-case 48-page local evaluation (**Recall@1 87.1%, Recall@3 97.6%, Recall@5 98.4%, MRR 0.920, Figures 17/17, Tables 12/12, Page refs 14/14, Unsupported 7/7**), live API showcase passes, and live Chrome UI verification of `"How does the book explain Bagging versus boosting?"` (`Table 7.2.1`, PDF p. 35, 0 HTTP 502 errors). Commit, push, and deployment remain pending user authorization. [Universal 48-page audit](docs/UNIVERSAL_48_PAGE_RAG_AUDIT.md).

- **10 December 2026 — Natural Gemini suggested questions & intelligent follow-up context (Option A)** — Added optional `suggested_questions` to `ExcerptAnswer` in `backend/app/answer_generator.py` (**0 extra Gemini calls**) with strict server-side `source_id` and quality validation (`extract_verified_suggestions`), wired into `backend/app/book_followups.py` with automatic fallback for deterministic calculator/table answers, while keeping `POST /ask` strictly `{"answer", "sources"}`. Added `prior_parent_ids_for()` in `backend/ui_api.py` and bounded deduplicated `prior_parent_ids` merging in `GroundedAnswerGenerator.answer()` (and `sources` forwarding in `frontend/src/api.ts` for local turns) so related follow-ups combine verified previous parents (text, formula, table, figure, worked example) + freshly retrieved extra chunks + 5-turn chat history without ever weakening the evidence gate or leaking context onto unrelated topics. Added `backend/tests/test_followup_context_and_suggestions.py`. Verified **222** offline backend pytest passes (11 skipped, 0 failed), Vite build pass (`10.64 s`), **252/252** protected hashes unchanged, live 7/7 multi-turn API checks (Bagging sequence, Japan isolation, Gradient Descent formula carry-forward, `POST /ask` contract), and real Chrome UI natural suggestion rendering + click follow-up (`0` errors). Commit, push, and deployment remain pending user authorization. [Universal 48-page audit](docs/UNIVERSAL_48_PAGE_RAG_AUDIT.md).

- **10 December 2026 — Clean cPanel MySQL database migration (`hpcalumn_niduslabai`)** — Updated `backend/app/history_db.py` to support dynamic `DB_NAME` and optional `DB_CA_CERT_PATH` (removing hardcoded `defaultdb` and mandatory Aiven CA cert while preserving UTC `+00:00` session and schema verification), added `backend/database/schema.sql`, updated `backend/.env.example` and `backend/tests/test_history_aiven.py`, and added offline unit tests in `backend/tests/test_history_db.py`. Applied clean 5-table `InnoDB`/`utf8mb4` schema (`anonymous_users`, `conversations`, `messages`, `message_sources`, `message_figures`) to cPanel MySQL (`hpcalumn_niduslabai`, `10.11.19-MariaDB-log`) with **no old Aiven data imported**. Verified **13/13** live CRUD/FK/cascade/isolation/reconnection checks, **6/6** live FastAPI chat-history integration tests, **225** offline backend pytest passes (11 skipped, 0 failed), **252/252** protected hashes unchanged, and clean `0`-row post-cleanup counts across all 5 tables. Commit, push, and deployment remain pending user authorization.

- **10 December 2026 — cPanel MySQL pooling & warm editorial Light+Dark UI with loader** — Added persistent thread-safe MySQL connection pooling (`LifoQueue`), `.env` mtime caching, `readonly=True` read sessions, and batched `WHERE message_id IN (...)` loading for `message_sources`/`message_figures` in `backend/app/history_db.py` and `backend/app/history_api.py` (cutting live remote cPanel query latency from `4,227.6 ms` cold to `258.8 ms` pooled read-only without changing RAG, schema, or API behavior). Upgraded `frontend/src/App.tsx` and `frontend/src/styles.css` with a ChatGPT/Antigravity/Cursor-style warm editorial Light + warm charcoal Dark theme (warm cream sidebar, solid terracotta primary actions, pill topbar buttons, clean soft rounded active chat history pill with no left accent stripe), persistent Light/Dark mode toggle (topbar + Settings), animated page loader, topbar progress bar, and sidebar skeleton shimmer. Verified **225** offline backend pytest passes (11 skipped, 0 failed), Vite production build pass (`8.96 s`), and real Chrome Light/Dark visual & reload persistence checks (`0` errors). Commit, push, and deployment remain pending user authorization.

- **10 December 2026 — Production deployment preparation (Vercel + cPanel NVMe)** — Added `frontend/vercel.json`, `frontend/.env.example`, and `VITE_API_BASE_URL` routing (`frontend/src/api.ts`, `frontend/src/BookVisual.tsx`) with `credentials: 'include'`. Added cPanel Phusion Passenger WSGI entrypoint (`backend/wsgi_app.py` + `backend/passenger_wsgi.py` shim) with CloudLinux `NPROC` thread caps and full FastAPI ASGI lifespan startup/shutdown, persistent NVMe storage path overrides (`NIDUS_DATA_ROOT`, `NIDUS_TEMP_DIR`), SHA-256 verified `/reference/Machine_Learning_Essentials.pdf` serving, production security middleware (`backend/app/security.py`), cross-origin CSRF allowlist and `COOKIE_SAMESITE` support, `cryptography` in `backend/requirements.txt`, placeholder-only `backend/.env.example`, and [deployment guide](docs/DEPLOYMENT.md). Deployed live on `https://niduslabai.vercel.app` + `https://nidusapi.hpcalumniassociation.com`.

- **10 December 2026 — Instant first-load, LiteSpeed CoW preloading & deterministic LRU caching** — Added fork-safe read-only MiniLM + Cross-Encoder master preloading (`backend/app/cache.py`, `backend/wsgi_app.py`), deterministic retrieval/cross-encoder `BoundedLRU(256)` caches, production verified standalone answer cache (`NIDUS_ANSWER_CACHE=1`, `BoundedLRU(128)`), and root `GET /` `DEPLOY_BUILD` marker (`build: 1`). Deployed live on cPanel (`ROOT = 43 ms`) & Vercel.

- **10 December 2026 — Antigravity-style live timer, real pipeline timing trace & PDF timing export (`DEPLOY_BUILD = 2`)** — Added real measured `pipeline_trace` (`total_ms`, `cached`, per-stage `perf_counter()` durations with non-overlapping ChromaDB duration) to companion UI responses in `backend/ui_api.py` (automatically stored in existing `messages.answer_details` JSON; `POST /ask` contract & DB schema untouched), rendered "Response timing" summaries in exported PDFs (`backend/app/history_pdf.py`) and TXT exports (`frontend/src/chatExport.ts`), and added a live ticking elapsed timer + collapsible Antigravity-style stage timeline with proportional bars (`frontend/src/App.tsx`, `frontend/src/styles.css`) for Light & Dark modes. Verified **238** offline backend pytest passes (`11` skipped, `0` failed), Vite production build (`10.60 s`), and real Chrome Light/Dark visual inspection (`Thought for 595 ms · 6 steps`, `0` errors). Awaiting approval to push Build `2`.

- **10 December 2026 — Dynamic 5-turn-pair context, natural Gemini follow-ups & multi-reference book synthesis (`DEPLOY_BUILD = 2`)** — Added `turn_index` (`1..5`) chronological labeling and natural semantic follow-up guidance (zero regex / zero hardcoded phrase lists) in `backend/app/chat_intent.py`, enforced strict `history[-WINDOW_SIZE:]` slicing inside `backend/ui_api.py`, enabled multi-reference supporting parent retention (`keep_supporting_context=True`) and multi-reference book-only synthesis (`max_length=10`, `max_output_tokens=3072`) for companion conversations in `backend/app/answer_generator.py` while keeping `POST /ask`, ChromaDB, embeddings, MiniLM, Cross-Encoder, calculator, citation verification, MySQL schema, and frontend design untouched. Verified **242** offline backend pytest passes (`11` skipped, `0` failed), Vite production build (`10.56 s`), actual Gemini API payload inspection (`0/2/3/5/20/100` turn pairs + conversation isolation), and live Gemini follow-up & out-of-book refusal verification. Not committed, pushed, or deployed; awaiting user approval.

- **10 December 2026 — Whole-second timers, real-time page loader & dual-layer anonymous device identity (`DEPLOY_BUILD = 2`)** — Changed live & summary timers to whole seconds (`1s, 2s, 3s…`, removing `ms`/decimal display), restored the real-time `Loading NidusLab…` initial loader (`150 ms` anti-flicker grace, zero fake delay), and added dual-layer anonymous device persistence (`__Host-nidus-device` cookie + first-party `localStorage` + `X-Nidus-Device` header with race-safe `INSERT IGNORE`, CORS allow/expose, user consent bar, and Settings toggle) in `backend/app/history_api.py`, `backend/app/security.py`, `frontend/src/api.ts`, `frontend/src/App.tsx`, `frontend/src/chatExport.ts`, and `frontend/src/styles.css`. Verified **244** offline backend pytest passes (`11` skipped, `0` failed), Vite production build (`10.22 s`), and real Chrome verification (consent grant, whole-second `1s`/`16s` timers, and exact chat history recovery after wiping all cookies). Not committed, pushed, or deployed; awaiting user approval.

- **10 December 2026 — Submission docs (`TEST_REPORT.md`, `ARCHITECTURE.md`, `AI_USAGE.md`, `README.md`) & transient Gemini retry (`DEPLOY_BUILD = 2`)** — Added `is_retryable_provider_error()` in `backend/app/answer_generator.py` for transient socket/5xx drops, added inline SVG favicon in `frontend/index.html`, created root `TEST_REPORT.md` (20 verified assessment questions across all 5 categories + 5 genuine mistakes with root causes), and updated `ARCHITECTURE.md`, `AI_USAGE.md`, and `README.md` with accurate completed architecture, honest AI disclosure, and step-by-step global (Vercel + cPanel) and local run instructions. Not committed, pushed, or deployed; awaiting user approval.
