# Phase 5 — Chunking and transcription audit

**Status** · Completed and approved

## Phase Objective

Build section-aware searchable segments backed by complete source records and confirm that text and structured content survive chunking.

## Why This Phase Was Necessary

Embedding input limits require small search units. Complete source records retain context and citation provenance.

## Technologies and Libraries Used

Python, Hugging Face Tokenizers, JSONL and pytest. Independent audits use PyMuPDF and separate verification scripts.

## Technical Explanation of How It Works

Prose is split at paragraph, sentence, line or word boundaries. Each segment carries stable IDs and exact character offsets. Tables, figures, formulas and examples stayed whole.

## Architecture and Data Flow

Phase 3/4 records → complete parents → smaller searchable children → verified transcription-v2 output.

## Implementation Details

`app/chunker.py` produced the original chunk set. An independent audit found five superscript errors. The approved `app/transcription_corrections.py` produced v2 without rewriting the original chunks.

## Important Configuration and Parameters

500 WordPieces target, 600 ceiling for complete prose, 256 input WordPieces including special tokens, and up to 24 WordPieces overlap. Page and section boundaries take priority.

## Input and Output Files

`backend/chunked/` is the original snapshot. `backend/versions/transcription-v2/chunked/` is active and includes `correction_log.json`. See the [correction report](../backend/audits/phase5/CORRECTION_REPORT_V2.md).

## Actual Results and Statistics

162 parents and 177 children. Original lengths ranged 8–255 WordPieces, average 131.85. All 771 blocks were retained, including 47 unindexed headers or folios. V2 corrected five superscripts across three records.

## Testing Methodology and Actual Test Results

Initial chunking passed 11 tests and two byte-identical runs. The v2 audit found 158 pass, zero failures and four figure review flags. Nineteen suite tests passed after correction and resynchronization.

## Problems Encountered

Raw text flattened m² and R² on PDF pages 6, 16 and 19. Correcting text requires new IDs for affected parents and children under content-based identity.

## Solutions Implemented

Preserved the raw extraction and restored only the five approved glyphs in v2. Three parent IDs and three child IDs changed, and 174 child IDs stayed identical.

## Known Limitations and Unresolved Issues

Short sections can produce smaller records. Prompt context must keep the four figure uncertainty notes available.

## Reproduction Commands

From `backend/` in PowerShell, with the approved inputs available.

```powershell
./.venv/Scripts/python.exe -m app.chunker --extracted scratch/extracted --output scratch/chunked
./.venv/Scripts/python.exe -m app.transcription_corrections --output scratch/corrected
./.venv/Scripts/python.exe -B audits/phase5/audit_corrections_v2.py scratch/correction-audit.json
```

## Dependencies on Previous and Next Phases

Depends on verified extraction and figures. Downstream embeddings and Chroma use v2. The correction CLI takes its baseline from the preserved original chunks.

## Current Approval Status

Phase 5 and the later controlled transcription-v2 correction were approved by the user.
