# Enhancement — Contextual follow-ups and book-grounded scenario reasoning

**Status** · Implemented. Final review approval pending.

## Phase Objective

Resolve casual follow-up wording within the latest five completed turns. Apply audited textbook methods to changed user inputs without inventing outcomes.

## Why This Phase Was Necessary

The companion chat could resolve a concept but could reject a valid changed input because the prior and current numerical inputs were checked as a combined model-generated string.

## Technologies and Libraries Used

Existing Gemini intent selection, FastAPI, Aiven MySQL, ChromaDB, Python Decimal, pytest, and Playwright.

## Technical Explanation of How It Works

Gemini can identify an earlier turn and a supported method. Python reads explicitly stated inputs from the original user messages, checks that contextual inputs concern the same method, and applies the latest explicit replacement. Previous assistant text and model-generated rewritten numbers never supply numerical inputs.

## Architecture and Data Flow

Owned saved conversation or companion context → latest five completed pairs and original current question → validated Gemini intent → existing book search or an audited scenario method → existing citation projection → existing answer, media and persistence flows.

## Implementation Details

- When a prior visual is relevant, the resolver retains the book reference in the search. Qualitative follow-ups use current verified evidence. Table observations alone cannot establish hypothetical causal effects.
- The companion supports the existing fitted house-price method, one scalar gradient-descent update from Equation 2.3.1, and decision paths from Figure 7.1.1. Each execution checks the source identity, page, metadata and supporting formula or branch text.
- The scalar update uses decimal arithmetic. The decision tree preserves strict `above` thresholds. Explicitly named incompatible references, changes to model assumptions and unbound numerical inputs are rejected.
- The calculator asks for a missing input when applicable. The follow-up fallback is “I couldn't find sufficient information about this in the provided book.”

## Important Configuration and Parameters

The existing five-completed-turn limit and Aiven settings still apply. Scenario inputs must be explicit and within supported ranges. Input history is limited to relevant original user messages.

## Input and Output Files

- `backend/app/chat_intent.py`, `backend/app/answer_generator.py` and `backend/ui_api.py` coordinate contextual requests.
- `backend/app/scenario_reasoning.py` checks sources and runs the established methods.
- Existing answer fields contain the original book method, substitutions, result and citations. Aiven schema and corpus files are unchanged.

## Actual Results and Statistics

Live Gemini routed a house-price follow-up from 70 m² to 80 m², retaining the original five-year age and changing the result from **$179,500 to $200,500**. Both answers cited viewer page 16. A learning-rate follow-up after Figure 2.3.1 cited viewer page 13 text. The preceding answer supplied the figure itself. A live loan-tree probe returned **Reject** for income above 40k and debt ratio 0.5, citing Figure 7.1.1 on viewer page 33. The scalar-update retry returned **1.4** from the original formula on page 13. A live table-method question returned the limitation that Table 1.2.1 contains observations rather than a distance-to-price formula, with a page 6 citation and no predicted price.

## Testing Methodology and Actual Test Results

- The final backend regression run returned **154 passed, 11 opt-in skips** in 56.35 seconds. Focused tests covered two changed inputs, scalar formula substitution, loan thresholds, missing parameters, an unsupported table scenario and citation verification.
- Playwright reported **12 passed, 3 opt-in skips**. Existing browser fixtures cover clarification after reload, citation navigation and chat history.
- The two selected real-Aiven replay tests passed in **98.32 seconds**. A mocked intent selected the paths while real MySQL persisted the turns, original inputs and verified references.

## Problems Encountered

A synthesized calculation request could previously fail the numerical guard when it carried a valid earlier input. The first live script also hit a Windows console Unicode encoding error. Initial scalar and table counterfactual probes returned provider HTTP 502 before reaching retrieval. One subsequent table-method probe produced only the caption when Gemini supplied a display label.

## Solutions Implemented

Input binding now reads the user's original text. Decimal arithmetic and exact-source checks protect the audited methods. Caption-only display is restricted to display requests, and a factual question cannot be rewritten into a caption request. The live probes were rerun with Unicode-safe JSON output.

## Known Limitations and Unresolved Issues

Deterministic execution supports the audited methods above and retains the existing ROC calculation. Arbitrary algebra, vectors, a second optimisation step, changes to coefficients and assumptions, and undocumented table outcomes require further source-specific support. Qualitative replies may cite supporting prose instead of a previous visual if the evidence for the claim comes from that prose. Live provider failures still surface as explicit errors.

## Reproduction Commands

- From `backend`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider`
- With `NIDUS_LIVE_HISTORY=1`: `./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_history_aiven.py -k "changed_inputs or clarification_and_original"`
- From `frontend`: `npm test -- --output=test-results/scenario-reasoning`

## Dependencies on Previous and Next Phases

The enhancement reuses the approved evidence, retrieval, calculator and citation verification. The assessment API, Aiven schema, index, embeddings and PDF viewer retain their existing behavior.

## Current Approval Status

Awaiting final review and approval. Phase 14 and deployment remain pending.
