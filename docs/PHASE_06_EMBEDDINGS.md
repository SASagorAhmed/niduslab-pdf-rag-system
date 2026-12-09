# Phase 6 — Local embeddings

**Status** · Completed and approved

## Phase Objective

Encode every searchable segment using the same local model used for query embeddings.

## Why This Phase Was Necessary

Vector similarity can retrieve related content even when questions use different wording.

## Technologies and Libraries Used

Sentence Transformers, PyTorch, NumPy and the pinned all-MiniLM-L6-v2 snapshot.

## Technical Explanation of How It Works

`LocalEmbedder.encode` checks input token counts and runs CPU inference in batches. It returns normalized float32 vectors.

## Architecture and Data Flow

Active segments → pinned tokenizer and model → vectors plus row-to-source references and verification report.

## Implementation Details

Model assets are hashed. No book text goes to an embedding service. Vector and reference hashes are recorded for alignment with Chroma.

## Important Configuration and Parameters

MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions, two CPU threads, batch size 16, and 256 WordPieces maximum.

## Input and Output Files

Active v2 `segments.jsonl` and `records.jsonl` feed `backend/embeddings/vectors.npy`, `references.jsonl` and [embedding_report.json](../backend/embeddings/embedding_report.json).

## Actual Results and Statistics

177 normalized vectors with zero missing or nonfinite rows. Inputs measured 8–255 WordPieces. The original measured run recorded 27.51 seconds model loading and 7.28 seconds inference. The v2 run recorded 8.42 and 5.00 seconds respectively.

## Testing Methodology and Actual Test Results

Initial suite run passed 14 tests. Independent v2 regeneration matched all 177 saved vectors bitwise. The 174 unchanged segment IDs also kept identical vectors across versions.

## Problems Encountered

Ordering errors can silently attach vectors to the wrong source. Initial model loading includes runtime startup.

## Solutions Implemented

Validate row IDs, parent IDs, input hashes, token counts, shape, finiteness and normalization before publishing.

## Known Limitations and Unresolved Issues

Timing depends on startup and machine load. Reproducibility was verified on the local machine.

## Reproduction Commands

From `backend/` in PowerShell, with the approved inputs available.

```powershell
./.venv/Scripts/python.exe -m app.embeddings --download-model --output scratch/embeddings
./.venv/Scripts/python.exe -m pytest -q tests/test_embeddings.py
```

## Dependencies on Previous and Next Phases

Depends on verified v2 chunks. The vector store checks the resulting hashes and row references.

## Current Approval Status

Approved by the user before Phase 7.
