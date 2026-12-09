# Enhancement — Textbook table verification

## Phase Objective

Audit all 15 textbook tables and investigate the Ridge exact-zero failure.

## Why This Phase Was Necessary

The reported answer missed a required comparison despite the source existing in the active corpus.

## Technologies and Libraries Used

PyMuPDF, copied ChromaDB, existing MiniLM and cross-encoder models, Gemini, pytest and Playwright.

## Technical Explanation of How It Works

The companion resolves precise table lookups against structured rows and columns. Other table queries send complete structure and verified excerpts to the grounded generator.

## Architecture and Data Flow

Question → table reference or semantic retrieval → current parent record → cell lookup or generated explanation → citation checks → answer and PDF viewer.

## Implementation Details

Named-table evidence selection supplements the existing relevance gate. Exact lookups can use their original data during an intent-provider failure. The confusion matrix displays its stored axes.

## Important Configuration and Parameters

Audits use transcription-v2 and a disposable copy of the approved index.

## Input and Output Files

See the [complete audit report](../TABLE_VERIFICATION_REPORT.md) for the inventory, evidence and changed files.

## Actual Results and Statistics

All 15 active tables matched the visual transcription. Named-table selection raised planned evidence coverage from 97 to 104 of 105 probes.

## Testing Methodology and Actual Test Results

The audit used seven retrieval probes and two cell answers per table. All 30 local cell answers verified against original data. Chromium verified all 15 tables and PDF pages. The production build passed.

## Problems Encountered

The live baseline encountered 29 HTTP 502 errors across 37 requests. The browser omitted stored confusion matrix axes. One cell probe used an ambiguous duplicate row label.

## Solutions Implemented

Added structured answer evidence and exact lookups, restored the axes, and disambiguated the duplicate-row probe by its data-row number.

## Known Limitations and Unresolved Issues

One semantic probe missed its table in the measured plan. Provider failures limited the full live baseline.

## Reproduction Commands

Use `backend/.venv/Scripts/python.exe -B tmp/table_audit.py` from the repository root for retrieval. Run `tmp/table_live.py` with the same interpreter for live answers. Set `NIDUS_AUDIT_OFFLINE=1` for the simulated outage and set `NIDUS_AUDIT_FILE` to keep answer run outputs separate. With a local backend and `NIDUS_REAL_VISUALS=1`, run `npm test -- tests/table-inventory.spec.ts` from `frontend`.

## Dependencies on Previous and Next Phases

This work reuses the approved PDF, table records, index and citation pipeline. Phase 14 remains pending.

## Current Approval Status

Audit and targeted fixes complete, awaiting approval. Deployment remains pending.
