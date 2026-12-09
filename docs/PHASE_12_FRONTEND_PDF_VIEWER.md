# Phase 12 — React frontend and PDF reference viewer

**Status** · Completed

## Phase Objective

Build a local research workspace for the approved FastAPI chatbot and let readers open cited pages of the original book.

## Why This Phase Was Necessary

A reader can verify the answer, table or figure without leaving the conversation or translating printed folios into PDF page numbers.

## Technologies and Libraries Used

React, TypeScript, Vite, Tailwind CSS, React-PDF and PDF.js, Lucide, React Markdown, KaTeX, and Playwright.

## Technical Explanation of How It Works

The frontend sends only the current question to the existing `POST /ask` endpoint and validates the exact response shape. References stay attached to the originating answer. A reference's viewer page is passed directly to React-PDF. Printed labels are extracted from the original PDF and used for display only. The lazy-loaded reader checks the document's SHA-256 before passing bytes to the bundled PDF.js worker.

## Architecture and Data Flow

React composer → Vite same-origin proxy → approved FastAPI pipeline → validated answer and citations → React Markdown and expandable references → original PDF and selected viewer page.

## Implementation Details

- Responsive paper-and-green research workspace with local chat history, settings, keyboard submission, Markdown, KaTeX, loading, copy and error states.
- Reference cards display the verified API fields and original PDF labels. Page controls cover direct entry, previous, next, zoom, fit to width and fullscreen.
- Vite serves one fixed document path, streaming the PDF from `backend/data`. No document copies, path browsing or backend routes were added.

## Important Configuration and Parameters

`NIDUS_BACKEND_URL` defaults to `http://127.0.0.1:8000`. The Vite dev and preview servers bind to loopback. `NIDUS_REAL_BACKEND=1` enables the real local-browser integration test. `NIDUS_TEST_PORT` can change the test server port.

## Input and Output Files

- `frontend/src/App.tsx`, `api.ts`, `Reader.tsx`, `page-labels.json`, `styles.css`
- `frontend/vite.config.ts`, `frontend/playwright.config.ts` and `frontend/tests/workspace.spec.ts`
- [Welcome](screenshots/phase12-welcome.png), [desktop citations and reader](screenshots/phase12-reference.png), [mobile reader](screenshots/phase12-mobile.png), [real calculator flow](screenshots/phase12-live-calculation.png)

## Actual Results and Statistics

The original PDF opened as a 48-page document. Navigation rendered viewer pages 1, 33, and 48. Figure 7.1.1 opened viewer page 33 while its card showed printed page 29. The real backend returned the $179,500 calculation, and its reference opened PDF page 16.

## Testing Methodology and Actual Test Results

**5 browser tests passed in 13.1 seconds**. Four used mocked responses or a deliberately blocked PDF fetch. One used the real local FastAPI, MiniLM, Chroma, reranker and Python calculator without a Gemini call. TypeScript checking and the Vite production build passed. Before-and-after SHA-256 checks across **234 protected backend files** found zero changes. In the real calculator run, backend startup took 10.92 s and logged 39.27 ms for embedding, 722.77 ms for retrieval including reranking, 0.43 ms for calculation and 728.90 ms for total backend request handling. These are single-run measurements. No fresh live Gemini inference was run during this phase.


### Final PDF reference navigation audit

Ran the React frontend in Chromium with the original PDF. The served bytes matched the canonical book SHA-256. Two focused Playwright cases rendered all 48 pages individually at desktop (1440 × 900) and mobile (390 × 844) sizes. Each viewport produced 48 distinct nonblank canvases, and PDF.js reported the expected viewer page for every render.

A mocked four-source answer verified that each card opened its own viewer page and that selection moved to the clicked card. The card pairs were viewer 16 / printed 12, viewer 33 / printed 29, viewer 47 / printed 43, and viewer 48 / printed 44. Printed labels were display-only. Direct entry, previous and next (including the page 48 boundary), and zoom passed on both viewports. The existing browser checks also covered fit to width, fullscreen, unsupported answers, provider errors and PDF load errors.

Playwright reported **6 passed, 1 skipped in 27.0 seconds**. The skipped case was the prior opt-in FastAPI calculation test. This focused audit used controlled API responses and the real book. A before-and-after SHA-256 comparison found **zero changes across all 234 protected backend files**. The PDF text layer remains disabled, so text selection is unavailable. No application changes were needed.
### Source evidence highlighting enhancement

The approved assessment endpoint retains its original request and response contract. The optional UI entry point (`uvicorn ui_api:app`, from `backend/`) adds `POST /ui/ask`, which reuses the existing pipeline and citation verification and returns a quote list aligned with each citation. The frontend can use the original endpoint when the companion route is unavailable. Historical chats without stored quotes still open the cited page.

The reader enables the PDF.js text layer. It requires a unique match on the cited viewer page, accounts for whitespace and common typographic ligatures, and uses DOM Range rectangles from the matching characters. A highlight is associated with its viewer page, quote and page-relative x, y, width and height. Structured table separators are treated as column boundaries, and the row match must stay on one visual line. Yellow marks show the matched words, a blue outline frames contiguous multiline evidence, and an underline distinguishes formulas or numeric expressions. Selection scrolls to the first mapped quote when space permits. The overlay follows the page scale and does not intercept text selection.

The PDF remains the checked original. Repeated, ambiguous, or unlocatable text is left unmarked. Extracted diagram descriptions, wrapped table rows and normalized equations can differ from the literal PDF text. For example, the house-price handler's rendered formula is a verified structured representation, while the source page gives its coefficients in prose. The viewer can show page 16 without marking a fabricated equation. The PDF text layer is now selectable where the source PDF contains text.

Playwright passed **7 tests in 19.0 seconds**. Tests covered a single line, a wrapped paragraph, a structured table row and cell, a formula underline, reference switching on and across pages, zoom alignment, page navigation, a failed match and mobile selection. A companion app run also compared `/ask` and `/ui/ask` on the real house-price case. The assessment JSON retained its two fields, and the UI response carried the approved quote. Their answers and citations agreed. All 234 protected backend files retained their hashes. Early browser runs exposed text-layer redraw timing and temporary canvas sizing errors during zoom. Stable PDF.js callbacks and a page aspect ratio obtained from the PDF viewport fixed the alignment.

[Desktop highlight](screenshots/phase12-evidence-highlight.png) · [Mobile highlight](screenshots/phase12-evidence-mobile.png). Both screenshots use controlled citation fixtures and the original PDF.


## Problems Encountered

The initial Vite toolchain used a native Rolldown binding blocked by Windows application control. Browser verification also exposed that PDF network errors needed explicit handling outside the rendering worker. One integration launch initially failed to connect across separate command sandboxes.

## Solutions Implemented

Used Vite 6 and the Rollup WASM package, fetched and checked the fixed PDF before rendering, and ran the frontend and real backend in the same verification session. The optional PDF reader bundle loads only when opened.

## Known Limitations and Unresolved Issues

Chat history is browser-local. Each question uses the existing stateless API. The original reader had no text layer. The highlighting enhancement enables text selection on pages with extractable text. PDF annotation links remain disabled. The built frontend requires equivalent routing when hosted. No deployment was performed. Vite reported larger bundle chunks and npm reported four low-severity advisories during installation. The welcome and UI-fixture screenshots are browser captures, with the calculator screenshot using the real backend.

## Reproduction Commands

From `backend/`, run `./.venv/Scripts/python.exe -B -m uvicorn app.main:app`. From `frontend/`, run `npm ci`, `npm run dev`, and open the Vite URL. Run `npm run build` for type checking and production bundling. Run `npm test` for browser tests. With the backend running, set `$env:NIDUS_REAL_BACKEND='1'` before `npm test` to include the real backend case. Install Playwright Chromium with `npx playwright install chromium` if a supported local browser is unavailable.

## Dependencies on Previous and Next Phases

Uses the approved Phase 11 API and verified reference book. Phase 13 remains pending.

## Current Approval Status

The Phase 12 frontend and PDF viewer were explicitly approved. The user separately approved the completed Source Evidence Highlighting enhancement on 9 December 2026. Phase 12 is fully approved. Phase 13 Full System Testing and Quality Assurance remains pending explicit instruction to start.
