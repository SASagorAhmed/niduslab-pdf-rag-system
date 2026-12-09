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
