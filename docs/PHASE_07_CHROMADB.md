# Phase 7 — Persistent ChromaDB index

**Status** · Completed and approved

## Phase Objective

Store the embeddings, source text and metadata in a persistent cosine collection and verify the reopened index.

## Why This Phase Was Necessary

Retrieval needs a persisted similarity index plus reliable links to complete records.

## Technologies and Libraries Used

ChromaDB PersistentClient, NumPy, filelock and pytest.

## Technical Explanation of How It Works

Batched deterministic upserts preserve segment IDs. A replacement index is staged and verified before publication. The prior collection remains available until reopen verification succeeds.

## Architecture and Data Flow

Vectors and segment text → ChromaDB cosine HNSW → local similarity search → matching child IDs and metadata.

## Implementation Details

`app/vector_store.py` verifies artifact hashes and row alignment. It stores the exact original float32 bytes in Base64 metadata for independent comparison.

## Important Configuration and Parameters

Collection `machine_learning_essentials`, cosine distance and upsert batches of 64. An empty Chroma printed-page string denotes the unnumbered cover represented as null in the original data.

## Input and Output Files

Inputs under `backend/embeddings/` and active v2 chunks. Active database under `backend/chroma_db/` with [index_report.json](../backend/chroma_db/index_report.json).

## Actual Results and Statistics

177 unique records after reopen and repeat upserts. All original vectors, texts, metadata and parent links matched. The initial five sample searches found the expected source in all five top-three lists.

## Testing Methodology and Actual Test Results

Seventeen tests passed at Phase 7. Tests covered repeat upsert, persistence, failed rebuild recovery and cosine-distance comparisons. Reopen verification passed again after the v2 cutover.

## Problems Encountered

Chroma's cosine index slightly renormalized 35 vectors. Chroma emitted a legacy configuration deprecation warning.

## Solutions Implemented

Stored exact vector bytes separately. The largest observed indexed component delta was 1.49 × 10⁻⁸.

## Known Limitations and Unresolved Issues

Indexed floating-point vectors may differ slightly from the original bytes. Chroma persistence and source provenance require consistent versioned inputs.

## Reproduction Commands

From `backend/` in PowerShell, with the approved inputs available.

```powershell
./.venv/Scripts/python.exe -m app.vector_store --db scratch/chroma_db --sample-searches
./.venv/Scripts/python.exe -m pytest -q tests/test_vector_store.py
```

## Dependencies on Previous and Next Phases

Depends on Phase 6 vectors and v2 chunk IDs. Supplies Phase 8 semantic search.

## Current Approval Status

Approved by the user before Phase 8.
