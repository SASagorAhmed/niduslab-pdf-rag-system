# Enhancement — Conversational intelligence and context-aware book search

**Status** · Implemented under explicit implementation approval. Final review approval pending.

## Phase Objective

Resolve follow-ups within the saved chat, clarify an ambiguous request once, and keep all factual answers grounded in the approved book.

## Why This Phase Was Necessary

The saved-chat adapter previously sent only the current question to the answer pipeline. A clarification could appear in the transcript without carrying its intent into the next request.

## Technologies and Libraries Used

FastAPI, React, Aiven MySQL, Gemini's existing query selector, the approved MiniLM and ChromaDB retrieval stack, pytest, and Playwright. There are no new dependencies.

## Technical Explanation of How It Works

The active request counts as one of five turns. The server reads at most four earlier completed pairs from the same owned conversation, in user-message order. The context reader loads their original questions, verified source references, and conversation-control metadata. It does not load previous assistant prose into the resolver or answer evidence. Explicit new topics stay independent. An explicit earlier-reference request can look back within the window.

## Architecture and Data Flow

Saved history turn → existing ownership check → bounded completed pairs → resolve or clarify → current corpus retrieval or exact cited-visual lookup → existing verification → existing Aiven turn transaction and React answer view.

## Implementation Details

- The clarification kind and contextual search interpretation are saved in existing assistant JSON details. The original user message is saved unchanged. A later request uses the latest completed clarification, including after a reload. An unresolved answer to that clarification closes the attempt.
- The existing Gemini query selector accepts exact allowlisted strings for spelling, abbreviations, and recognized informal paraphrases. For an ambiguous visual reference with a metadata-matching cue, the resolver offers only substitutions from the verified citations. Invalid selections fall back to clarification. Bare ambiguous references ask for clarification directly.
- Companion retrieval can widen the candidate list from five to eight and use thresholded hybrid retrieval if reranked evidence is still missing. Every candidate passes the existing evidence gate. Exact-detail refusals and Python calculator routing are preserved.
- A request to show one uniquely identified original visual can return its verified caption directly. The caption must occur in the current approved parent and still passes citation projection and verification. The existing asset cards open the exact page.
- Saved history replies use the requested book-only fallback when evidence is insufficient. Gemini availability and rejected citations still use the existing error paths.

## Important Configuration and Parameters

The saved-chat window is five including the active request. Failed requests without an assistant message do not contribute a completed pair. The assessment endpoint and the stateless companion fallback retain their existing behavior.

## Input and Output Files

- `backend/app/conversation_context.py` resolves references, topic cues, and clarification replies.
- `backend/app/history_api.py` reads the bounded pairs and persists the existing messages and additional JSON details.
- `backend/ui_api.py`, `backend/app/answer_generator.py`, and `backend/app/ui_normalization.py` integrate contextual search and book verification.
- `frontend/src/api.ts`, `frontend/src/App.tsx`, and `frontend/src/styles.css` carry and show a search interpretation in the current design.
- `backend/tests/test_conversation_context.py`, `backend/tests/test_history_aiven.py`, and `frontend/tests/conversation-context.spec.ts` verify the enhancement.

## Actual Results and Statistics

The live Gemini conversation answered the initial gradient-descent question in 8.05 seconds and the follow-up in 9.49 seconds, both with verified viewer page 13. The follow-up preserved the original message and resolved its search to `How does gradient descent work?`. A subsequent machine-language question returned the requested fallback and no sources in 6.07 seconds. Durations are end-to-end for one isolated Windows test conversation, including Aiven activity.

## Testing Methodology and Actual Test Results

- Final full offline backend regression **143 passed, 9 opt-in skips** in 44.21 seconds. Focused context and historical normalization tests **12 passed**. The focused check after the earlier-reference loop guard returned **8 passed**.
- Mocked Playwright and local PDF navigation **11 passed, 3 opt-in skips**, in 30.4 seconds. The new browser case reloaded a clarification, sent the original reply, and opened PDF page 13. Historical screenshots were written only to a separate test-output directory.
- Local real-backend Playwright **3 passed** in 9.8 seconds, including both visual tests and the historical calculator check. The calculator test isolates saved history to avoid creating database fixtures.
- Aiven history integration **5 passed** on both runs, including the numbered-visual fix rerun in 209.46 seconds. The new test reopened the conversation, retained both original questions, checked the figure citation and metadata, and verified the four-pair lookup while all eight saved turns remained available. The test deletes only its disposable identity and conversation data.
- Historical live Gemini tests **4 passed** in the final 22.88-second run, including the provider smoke test and three assessment API cases. The separate conversational probe results are recorded above.
- Frontend production build passed, with existing Vite directive and chunk size warnings.

## Problems Encountered

Early focused tests found that a second vague diagram request could be mistaken for a topic, and ordinal parsing lacked the noun capture. An exact numbered display request also needed to keep the content type as part of its lookup key.

## Solutions Implemented

The resolver distinguishes generic request grammar from short topic replies, captures ordinal position and source type, and retains full numbered labels for metadata matching. Exact detail requests still stop at the original evidence gate.

## Known Limitations and Unresolved Issues

Contextual mode requires the saved chat path. During an Aiven outage the existing local fallback is stateless. The resolver recognizes bounded reference and clarification patterns. Unresolved references either ask for a single clarification or use the requested fallback after that attempt. Live probes are limited samples. No new retrieval corpus benchmark or memory benchmark was run.

## Reproduction Commands

- From `backend`, run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`.
- With `NIDUS_LIVE_HISTORY=1`, run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_history_aiven.py`.
- With `RUN_GEMINI_LIVE=1`, run `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_gemini_live.py tests/test_ask_api.py -k live`.
- From `frontend`, run `npm run build` and `npm test -- --output=test-results/conversation-regression`. For real-asset and calculator cases use the local UI backend and the existing opt-in flags.

## Dependencies on Previous and Next Phases

This enhancement uses the approved corpus, existing anonymous ownership and Aiven tables, existing Gemini client, citation verifier, Python calculator, and visual components. There is no database migration or corpus rebuild. Phase 14 remains pending.

## Current Approval Status

Implementation approval was explicit. Completion is awaiting review and approval. Deployment and Phase 14 were not started.
