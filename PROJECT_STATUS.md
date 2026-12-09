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

## Outstanding work

- Broader semantic grounding checks remain outstanding.
- Preserve the four figure uncertainty notes for Figures 3.4.1, 5.5.1, 8.2.1
  and 9.3.1. Exact unlabelled chart values cannot be cited as observed facts.
- The API defaults to the existing 12-candidate reranker. Hybrid-only mode remains available and can miss required evidence.
- Full testing and the submission demo remain pending. The local API exposes `GET /health` and `POST /ask`.

Before starting a phase, read this tracker and its prerequisite phase notes.
Record new results in the phase document and [changelog](CHANGELOG.md).
Record approval only after the user explicitly confirms it.
