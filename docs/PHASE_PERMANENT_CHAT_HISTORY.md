# Phase — Permanent anonymous chat history

**Status** · Implementation completed, verification results below. Approval pending.

## Phase Objective

Persist chat history in Aiven MySQL for the same anonymous browser, with conversation creation, restoration, renaming, deletion and search.

## Why This Phase Was Necessary

The chat originally stored turns in browser local storage. Server persistence associates each conversation with an anonymous browser identity and preserves the verified answer and source metadata together.

## Technologies and Libraries Used

FastAPI, React, PyMySQL 1.1.2, Aiven MySQL, InnoDB, pytest and Playwright.

## Technical Explanation of How It Works

The history API issues a server-generated UUIDv4 in a persistent `__Host-nidus-device` cookie with Secure, HttpOnly and SameSite=Strict. It checks ownership on each conversation operation. Device identification uses that cookie. Search is scoped to the owner and matches titles and question text.

## Architecture and Data Flow

React calls the same-origin history endpoints. The server commits a question before generation. It calls the existing verified UI answer path, then commits the assistant message, source rows and figure rows in one transaction. Restoration reconstructs the existing answer presentation, including book passages, supporting excerpts and follow-ups.

## Implementation Details

The ordered SQL migration creates `anonymous_users`, `conversations`, `messages`, `message_sources` and `message_figures`. Foreign keys cascade conversation deletion to its dependent rows. A unique conversation, turn and role constraint prevents duplicate message pairs on retry. Each database operation opens a certificate- and hostname-verified TLS connection with a UTC session. The history adapter is attached to `ui_api:app`. The assessment `POST /ask` retains its original request and response.

## Important Configuration and Parameters

Database connection settings come from `backend/.env` or process environment overrides. The expected schema is `defaultdb`. The client loads the configured CA file and requires the server to offer TLS before sending authentication data. Same-origin HTTPS is required for the Secure cookie in production. Cookie lifetime is one year and refreshes when listing history.

## Input and Output Files

- `backend/migrations/001_chat_history.sql` and `backend/app/history_db.py` create the schema.
- `backend/app/history_api.py` stores conversations and verified results through `backend/ui_api.py`.
- `frontend/src/App.tsx`, `frontend/src/api.ts`, `frontend/src/styles.css` and the Vite proxy connect the React chat.
- `backend/tests/test_history_aiven.py` and `frontend/tests/history.spec.ts` verify persistence and UI behavior.

## Actual Results and Statistics

The migration created five base tables in Aiven `defaultdb`. Replaying the migration reported the same five tables. The history lifecycle run verified storage of both message roles, references, book passages, figure metadata and a question whose provider request failed. The final database inspection confirmed TLS 1.3, UTC session time and zero rows in all five tables after test cleanup.

## Testing Methodology and Actual Test Results

- The final offline backend regression run returned **132 passed, 7 skipped in 55.44 seconds**. The seven skips include three opt-in Aiven cases run separately. ChromaDB emitted 24 existing configuration deprecation warnings.
- The final opt-in real-Aiven run returned **3 passed in 84.56 seconds**. Synthetic answer fixtures exercised cookie attributes, ownership, search, restoration, duplicate retries, foreign keys, cascading deletion, UTC session settings and reconnection. The actual calculator path saved and restored `179,500` and its page 16 formula citation. A live Gemini response was outside this verification run.
- Playwright reported **10 passing cases and one opt-in real-backend browser case skipped** in per-test output. The test runner did not return its final summary. The new history test exercises the UI with mocked HTTP responses and verifies that a restored citation opens viewer page 17. [Browser output](../frontend/test-results/history-final/).
- The frontend TypeScript and production build passed with existing bundler directive and chunk-size warnings.

## Problems Encountered

A browser regression caught keyboard submission racing the initial history request. The first legacy Playwright run refreshed five existing Phase 12 screenshots in `docs/screenshots`. Their earlier copies were unavailable in this workspace.

## Solutions Implemented

The composer waits until history initialization completes. Legacy screenshots now go to Playwright test output paths. The server rejects MySQL endpoints without TLS support before authentication.

## Known Limitations and Unresolved Issues

History is scoped to the browser cookie. Clearing it or opening another browser profile starts a separate account. Existing local-only chats stay local. A history startup failure is shown in the UI and enables the legacy local-only mode for that page session. A provider failure leaves a question with no saved assistant message. History search uses substring matching, and no large-history performance benchmark was run. No deployment or public-service performance verification occurred.

## Reproduction Commands

- From `backend`: `./.venv/Scripts/python.exe -B -m app.history_db`
- From `backend`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`
- From `backend` with `NIDUS_LIVE_HISTORY=1`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_history_aiven.py`
- From `frontend`: `npm run build` and `npm test -- --output=test-results/history-final`

## Dependencies on Previous and Next Phases

This phase uses the verified Aiven CA configuration and the existing evidence response. ChromaDB, embeddings, the reference PDF, extraction records, Gemini, calculator, citation verification and PDF reader were preserved. The earlier Aiven backup stays in place. Deployment remains pending.

The additive [chat management and export follow-up](PHASE_CHAT_MANAGEMENT_EXPORT.md) uses this schema and ownership model.

## Current Approval Status

Awaiting explicit approval for the permanent chat-history phase. No later phase or deployment was started.
