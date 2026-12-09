# Phase 8 — Semantic retrieval

**Status** · Completed and approved

## Phase Objective

Retrieve configurable Top-K evidence and resolve child hits to their full source parents.

## Why This Phase Was Necessary

A matching search segment can omit context that the complete parent retains.

## Technologies and Libraries Used

LocalEmbedder, ChromaDB and a small Python metadata and token-overlap reranker.

## Technical Explanation of How It Works

Cosine results are retrieved first. The hybrid strategy reorders the first 12 candidates with content-type cues and lexical overlap. The child is verified and joined to its parent.

## Architecture and Data Flow

Question → local embedding → cosine lookup → optional rerank and filters → segment, parent and source metadata.

## Implementation Details

Implemented `app/retriever.py`, dataset loading and evaluation. Opened a temporary copy of the active v2 index for measurement.

## Important Configuration and Parameters

Default strategy is hybrid. Top-K, content type and raw cosine cutoff are configurable. The cutoff defaults to disabled. Metadata and lexical bonuses are 0.12 each.

## Input and Output Files

[38-question dataset](../backend/evaluation/retrieval_questions.json) and [evaluation report](../backend/evaluation/retrieval_report.json). Inputs are active v2 chunks and Chroma.

## Actual Results and Statistics

On 30 answerable questions hybrid reached 86.7% Recall@1, 93.3% Recall@3, 96.7% Recall@5 and MRR 0.903. All 190 returned top-five hits resolved to parents.

## Testing Methodology and Actual Test Results

Compared cosine, metadata and hybrid rankings plus threshold sweeps. Twenty-three tests passed at the Phase 8 milestone.

## Problems Encountered

Ridge prose ranked ahead of the designated table. The ROC figure initially ranked second. The overfitting definition ranked 80th.

## Solutions Implemented

Explicit table filtering put Ridge/Lasso Table 3.5.1 first. A figure cue promoted ROC Figure 5.3.1 to first. Phase 8.1 investigated the overfitting miss.

## Known Limitations and Unresolved Issues

Cosine thresholding accepted unsupported questions close to real content, such as exact salaries and raw plot coordinates.

## Reproduction Commands

Run from `backend/` in a disposable copy with the approved v2 inputs available. These commands regenerate evaluation files at their default paths.

```powershell
./.venv/Scripts/python.exe -m app.retrieval_evaluation
./.venv/Scripts/python.exe -m pytest -q tests/test_retriever.py
```

## Dependencies on Previous and Next Phases

Depends on the verified active index. Phase 8.1 compares alternate ranking and answerability screening.

## Current Approval Status

Approved by the user before Phase 8.1.
