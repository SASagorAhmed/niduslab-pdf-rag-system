# Bonus phase — Contextual book figures and tables

**Status** · Implemented and tested locally. Approval pending.

## Phase Objective

Show the original figures and tables cited in a book answer, with captions and navigation to the corresponding PDF viewer page.

## Why This Phase Was Necessary

The existing answer and PDF reference flow let readers verify visual evidence by opening the book. Inline artwork and tables reduce the steps needed to inspect that same evidence.

## Technologies and Libraries Used

FastAPI, React, PyMuPDF, the existing extracted PNGs and table records, pytest, and Playwright.

## Technical Explanation of How It Works

Figure and table cards come from the answer's verified sources. Each card requests its original visual by matching content type, section, viewer page and label to exactly one active record. Restored chats use the same path.

## Architecture and Data Flow

Existing answer or restored chat → verified source → companion visual API → original artwork or structured table → existing PDF viewer and evidence selection callback.

## Implementation Details

`GET /ui/book-visual` takes `kind`, `page`, `label`, and `section`. It returns the original caption and complete structured table when available. Adding `image=true` returns a PNG of the corresponding figure or table. Figure PNGs copy pixels from the existing verified page renders. When complete structured table data is unavailable, its verified bounding box is rendered from the checksum-matched original PDF. Missing or unmatched images return HTTP 404 and leave the navigable reference visible.

## Important Configuration and Parameters

The active transcription-v2 records and existing 1.5× page renders supply the figures. Crop bounds are in PDF points, with separate bounds for artwork sharing a page. The Vite proxy forwards the companion route. Viewer page numbers are 1-based.

## Input and Output Files

- `backend/app/book_visuals.py` serves metadata and original artwork.
- `backend/ui_api.py` attaches the companion route.
- `frontend/src/BookVisual.tsx` displays figures and scrollable semantic tables.
- `frontend/src/App.tsx` invokes the current citation selection callback for visual clicks.
- [Figure crop review](../tmp/pdfs/contextual-figure-crop-review.png) and [browser test output](../frontend/test-results/contextual-book-visuals/) contain scratch verification evidence.

## Actual Results and Statistics

All **18 figure crops** matched the underlying extracted render pixels and were visually reviewed. All **15 structured tables** returned exactly the stored headings and rows. Two same-page figures rendered independently on viewer page 27. The tested table opened viewer page 6.

## Testing Methodology and Actual Test Results

- Backend suite **135 passed, 8 skipped** in 46.49 seconds. The new tests include complete corpus coverage, citation matching, missing asset handling, and a table crop fallback.
- Two focused Playwright tests passed in 6.6 seconds. The answer request used a fixture, while the local visual service and PDF viewer served the actual book assets. Checked desktop, a 390 px mobile viewport, original captions, multiple visuals, missing-image fallback, and exact PDF pages.
- Frontend production build passed. Vite reported existing directive and large-chunk warnings.
- Four live answer probes produced one verified figure citation, two responses with empty sources, and one HTTP 502. The successful ROC question cited Figure 5.3.1 on viewer page 27 in 11.87 seconds end to end. A subsequent request through the running NidusLab frontend returned that figure as HTTP 200 `image/png`. Neither live table probe returned a verified citation.

## Problems Encountered

The installed PyMuPDF returned pixmap bounds as a tuple and raised a library-specific exception for missing images. The initial live contour answer returned HTTP 502 and the initial housing table question returned no verified sources.

## Solutions Implemented

The figure renderer now converts the pixmap bounds explicitly and reads file bytes through the filesystem API. It handles missing and invalid artwork as unavailable. The UI retains the page reference when the artwork cannot be displayed.

## Known Limitations and Unresolved Issues

The visual service displays only figures and tables present in verified answer sources. Provider failures or unsupported responses can therefore produce no inline cards. Crops are tied to the current PDF and reviewed records. Wide tables scroll horizontally on narrow screens, and the original page remains available for zooming.

## Reproduction Commands

- From `backend` run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`.
- Start `ui_api:app` locally. From `frontend`, set `NIDUS_REAL_VISUALS=1` and point `NIDUS_BACKEND_URL` at that backend, then run `npm test -- --output=test-results/contextual-book-visuals tests/book-visuals.spec.ts`.
- From `frontend` run `npm run build`.

## Dependencies on Previous and Next Phases

This feature uses the existing figure audit, table extraction, active retrieval metadata, citation verification, PDF.js viewer, and highlighting. The corpus, original PDF, embeddings, ChromaDB, and assessment `POST /ask` contract are preserved.

## Current Approval Status

Awaiting explicit approval of the bonus feature. Deployment remains pending.
