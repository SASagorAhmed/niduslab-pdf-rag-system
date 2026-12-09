# Enhancement — Gemini intent routing with strict book-only answers

**Status** · Implemented under explicit authorization. Final approval pending.

## Phase Objective

Allow natural casual conversation and route every factual or academic request to verified book evidence.

## Why This Phase Was Necessary

The interrupted dynamic-routing prototype permitted a separate general-knowledge answer path for unrelated factual questions. The final policy removed that path. Prior companion routing also depended on fixed patterns to resolve several common requests.

## Technologies and Libraries Used

The existing Gemini client, Pydantic schema validation, FastAPI, Aiven, the existing book retrieval and verification pipeline, React, pytest, and Playwright. No new dependencies or migrations were needed.

## Technical Explanation of How It Works

Gemini classifies the companion request as social, factual, mixed, or requiring clarification. It can select a natural social response from a closed response field. That field cannot return free-form factual content. Even a factual request wholly unrelated to machine learning takes the factual route. A factual answer needs verified book evidence or uses the approved fallback.

## Architecture and Data Flow

Original message and up to five completed pairs → validated Gemini intent → conversational reply, persisted clarification, or fresh book retrieval → existing evidence and citation verification → existing UI and persistence. In grounded Gemini calls the current message and intent context are separate from book evidence.

## Implementation Details

- `chat_intent.py` sets the route schema and validates fields by route. The classifier can retry once on malformed output or selected transient errors. Exhausted retries surface a provider error.
- The companion routes preserve the original message. Concise answers are shown directly, with supporting passages under References. **WHAT THE BOOK SAYS** and **NIDUSLAB EXPLANATION** are used when separating an original formula or supporting passages from a detailed explanation improves clarity. Mixed replies keep the social line separate.
- Saved chats use the existing owner-scoped Aiven transaction and message JSON. The current request is separate from the latest five completed pairs. Earlier turns remain stored.
- Follow-up requests can use evidence-backed visual metadata. The existing calculator still receives its original recognized request, and normalized calculations cannot add user-entered numbers absent from the question or pending clarification.

## Important Configuration and Parameters

Uses the existing Gemini and Aiven settings. An exhausted intent request is distinguishable from insufficient book evidence. The companion fallback is exactly “I couldn't find sufficient information about this topic in the provided book.” The assessment fallback retains its existing required wording.

## Input and Output Files

- `backend/app/chat_intent.py`, `backend/app/answer_generator.py`, `backend/app/main.py`, `backend/app/history_api.py`, and `backend/ui_api.py` handle classification, context and routing.
- `frontend/src/api.ts` and `frontend/src/App.tsx` display book and social content separately. The existing export paths preserve the separate social line.
- `backend/tests/test_chat_intent.py`, `backend/tests/test_history_aiven.py`, and `frontend/tests/strict-book-intent.spec.ts` verify the feature.

## Actual Results and Statistics

The first live classification run matched **8/12**, with four provider or schema failures. A repeat after tightening the schema prompt matched **12/12**. After adding abbreviation hints, a repeat matched **9/12**, and the final isolated full run matched **11/12** (social **2/3** and **3/3** for each other class). The remaining farewell case did not return a valid decision in that run and classified correctly on three isolated diagnostic calls. No validated decision was routed to the wrong class on these runs. This is a small test sample.

## Testing Methodology and Actual Test Results

- The dynamic-format follow-up passed **147 offline backend cases with 10 opt-in cases skipped** and **12 browser cases with 3 opt-in cases skipped**. A focused browser rerun covered direct, detailed, and formula layouts. The frontend build and local health check passed.

- Offline backend regression **147 passed, 10 skipped**. Tests cover malformed structured output, safe social output, five-pair context, routing, and rejection of an invented quote.
- Historical browser regression **11 passed, 3 opt-in skips**. The added browser format case passed separately. The three opt-in real backend browser cases passed separately, exercising both original visual tests and the historical calculator citation.
- Real Aiven integration **5 passed** in 208.60 seconds. The classifier was mocked for the new persistence path. Checks include clarification after reopening, figure metadata, the five-pair lookup, owner isolation, and calculator persistence. The final post-hint clarification replay also passed in 76.26 seconds.
- Live Gemini historical checks **4 passed**. The live held-out rerun also passed after the initial schema failures.
- The companion live greeting returned a social reply. The earthquake request returned the exact book-only fallback with empty sources. The ambiguous optimisation prompt returned a clarification question. The first abbreviated reply was treated as unresolved. After adding book terminology hints, the live `GD.` reply resolved to gradient descent and returned a verified citation on viewer page 13 in 4.62 seconds. A separate follow-up about updating weights also cited viewer page 13.
- Frontend production build passed.

## Problems Encountered

Early provider output sometimes populated a book-only field on a clarification response. The validator correctly rejected it, but the initial run exposed four user-visible provider or schema failures. A brief abbreviation also needed a grounded terminology hint to reliably continue the tested clarification.

## Solutions Implemented

The prompt now names which fields are active for each route. A retry after malformed output explicitly asks Gemini to omit inactive fields. The validator still rejects unsupported response choices and mixed-up fields. The existing corpus-derived spelling and abbreviation candidates are optional Gemini hints and never decide the route.

## Known Limitations and Unresolved Issues

Casual responses use a bounded set of safe responses chosen by Gemini. Classification can fail or misroute; the closed social response field keeps a misclassified question from receiving a free-form factual answer. The five-pair limit is for context only. Context text is capped per message. End-to-end latency varies with Gemini and retrieval.

## Reproduction Commands

- From `backend`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`
- Set `NIDUS_LIVE_INTENT=1` and run `tests/test_chat_intent.py` with pytest and `-s` for the live route results.
- Set `NIDUS_LIVE_HISTORY=1` and run `tests/test_history_aiven.py`.
- Set `RUN_GEMINI_LIVE=1` and run `tests/test_gemini_live.py tests/test_ask_api.py -k live`.
- From `frontend`: `npm run build` and `npm test -- --output=test-results/strict-book-intent`.

## Dependencies on Previous and Next Phases

The companion enhancement preserves the assessment route, retrieval and reranking, citation verification, approved corpus, ChromaDB, embeddings, calculator, Aiven schema, and existing figure and table assets and viewer.

## Current Approval Status

Final approval pending. Deployment and Phase 14 remain pending.
