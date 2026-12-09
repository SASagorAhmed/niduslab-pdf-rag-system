# Permanent chat history follow-up — Management, export, and privacy

**Status** · Implemented and verified in the local application and isolated Aiven integration tests. Approval pending.

## Phase Objective

Provide complete conversation controls, date display, printable exports, and device-scoped bulk deletion using the existing chat-history system.

## Why This Phase Was Necessary

The first history implementation supported individual management and restoration. It did not expose exports, display conversation dates, or offer bulk deletion.

## Technologies and Libraries Used

React, native browser dialogs and downloads, Clipboard API, FastAPI, PyMuPDF, Playwright, pytest, and the existing verified TLS connection to Aiven MySQL.

## Technical Explanation of How It Works

The sidebar shows the creation time in the browser's timezone. New chats use the existing first-question title, up to 255 characters, and can be renamed. Questions and verified answers continue to save automatically. A conversation's three-dot menu exposes Rename and Delete. Settings exposes Clear All Chats and requires a separate permanent-deletion confirmation.

## Architecture and Data Flow

The same-origin UI uses the existing secure anonymous cookie. Every saved export and mutation is scoped to the cookie's owner. The saved conversation response supplies original answer content, stored source fields and supporting excerpts, and figure metadata. TXT, JSON, copy, and print are built from that response. PDF renders the same saved representation on the server.

## Implementation Details

| Endpoint | Behavior |
| --- | --- |
| `GET /ui/history?q=…` | Lists or searches the current browser's conversations. Includes UTC creation and update timestamps. |
| `GET /ui/history/{conversation_id}` | Restores the owner's conversation, with UTC conversation, question, and answer timestamps. |
| `PATCH /ui/history/{conversation_id}` | Validates the name and commits the rename in MySQL. |
| `DELETE /ui/history/{conversation_id}` | Deletes the selected owned conversation in a transaction. |
| `DELETE /ui/history` | Locks the authenticated anonymous user row and deletes matching conversations in one transaction. A missing identity returns HTTP 401. |
| `GET /ui/history/{conversation_id}/export.pdf` | Returns a PDF attachment for an owned conversation. An unknown or foreign conversation returns HTTP 404. |

The existing foreign keys cascade deletion to messages, message sources, and message figures. Bulk delete preserves the anonymous user row and cookie. The creation route also locks the owner row so creation and bulk deletion serialize for the same device. There is no schema migration.

## Important Configuration and Parameters

Exports use the existing cookie and MySQL configuration. History responses remain `Cache-Control: no-store`. The clipboard requires browser permission and print uses the browser dialog.

## Input and Output Files

- `backend/app/history_api.py` supplies owner-scoped deletion, dates, and PDF export.
- `backend/app/history_pdf.py` renders the stored title, date, questions, book passages, explanation, source details, excerpts, and figure metadata.
- `frontend/src/chatExport.ts` formats TXT, JSON, copied text, and the print view. `frontend/src/HistoryDialog.tsx` supplies the confirmation and rename dialog shell.
- `backend/tests/test_history_aiven.py`, `backend/tests/test_history_pdf.py`, and `frontend/tests/history.spec.ts` cover the new behavior.

## Actual Results and Statistics

Real Aiven tests verified that deleting conversations cascades to message, source, and figure rows. Clearing one device's history preserved that device's identity and the second device's saved conversation. A PDF downloaded through the actual history endpoint retained the original Greek symbol, figure and table labels, verified viewer pages, and saved excerpts.

## Testing Methodology and Actual Test Results

- Live Aiven integration returned **4 passed** in 133.77 seconds. Tests used disposable anonymous accounts and synthetic answer fixtures except for the existing real calculator case.
- The live bulk-delete and PDF case passed again after the final wrapping and transaction changes in 57.54 seconds.
- The offline backend suite returned **133 passed, 8 skipped** in 49.04 seconds.
- Playwright reported **10 passing cases and 1 opt-in skip** in per-test output. The Windows runner did not return its final summary. The new browser case used a history API fixture to verify desktop and mobile management, confirmation cancellation, error and success feedback, reload, all three download actions, exact JSON content, clipboard, print, and restored PDF navigation.
- Rendered a representative PDF with Poppler and visually inspected its layout and Greek and Bengali text. A separate multipage test checks that long tokens, repeated paragraphs, and end-of-document references remain present.
- The frontend production build passed with existing bundler warnings.

## Problems Encountered

The default PDF layout clipped unbroken tokens. PDF text extraction can also return line breaks inside phrases and represent shaped characters differently from the original text.

## Solutions Implemented

PDF generation adds invisible wrap opportunities to long tokens and retains intentional line breaks. The regression test counts all 700 characters from an unbroken question and normalizes extraction whitespace before checking repeated text.

## Known Limitations and Unresolved Issues

PDF and print include text, references, and figure metadata. They do not embed source-book pages or figure images. The PDF preserves Markdown and math as stored text. JSON and TXT are available for exact stored text and metadata. When Aiven history is unavailable, the existing local fallback can export TXT or JSON and use browser printing. Direct PDF download requires a saved server conversation. Clearing local fallback history affects this browser's local copy only. Previously downloaded or copied files are outside chat deletion.

## Reproduction Commands

- From `backend`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`
- From `backend` with `NIDUS_LIVE_HISTORY=1`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_history_aiven.py`
- From `frontend`: `npm run build` and `npm test -- --output=test-results/history-management-final`

## Dependencies on Previous and Next Phases

This follow-up reuses the existing migration, TLS configuration, anonymous identity, and verified answer path. It preserves the assessment API, retrieval, Gemini, calculator, ChromaDB, embeddings, original PDF, and PDF viewer and highlighting. Deployment remains pending.

## Current Approval Status

Awaiting explicit approval of the chat-history follow-up.
