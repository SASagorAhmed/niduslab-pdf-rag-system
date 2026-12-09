# Phase 8.1 — Retrieval improvement and evidence screening

**Status** · Completed and approved

## Phase Objective

Recover the overfitting definition and evaluate ways to screen unsupported questions.

## Why This Phase Was Necessary

A definition can rank poorly under cosine retrieval, and a relevant passage may lack the requested detail.

## Technologies and Libraries Used

MiniLM embeddings, local cross-encoder ms-marco-MiniLM-L6-v2, BM25, rank fusion and pytest.

## Technical Explanation of How It Works

Compared query expansion, larger hybrid pools, BM25, reciprocal-rank fusion and cross-encoder reranking. Evidence screening was evaluated separately from relevance.

## Architecture and Data Flow

Original question and optional expansion → dense and lexical rankings → fused candidates → optional local reranking → separate evidence screen.

## Implementation Details

`app/retrieval_experiment.py` runs the comparisons. `app/evidence_evaluation.py` measures cosine, coverage, coherent multi-parent, field and cross-encoder relevance policies.

## Important Configuration and Parameters

The cross-encoder is pinned at `233902d25c440f23af6f7d6e94d2946bac0bee0a`. Compared 12 and 24 candidates. Screen thresholds were calibrated on the original 38 questions.

## Input and Output Files

[Phase 8.1 report](../backend/evaluation/PHASE_8_1_REPORT.md), [per-question rankings](../backend/evaluation/retrieval_rankings_8_1.json) and [evidence comparison](../backend/evaluation/retrieval_report_8_1.json).

## Actual Results and Statistics

62 questions, 42 answerable and 20 unsupported. Cross-encoder 12 reached Recall@1 83.3%, Recall@3 and @5 100%, MRR 0.913. Overfitting moved from rank 80 to rank 1. Median CPU latency rose from 23 ms baseline to 474 ms.

## Testing Methodology and Actual Test Results

Compared methods on identical questions. Verified all active artifact hashes. Twenty-seven tests passed at the Phase 8.1 milestone.

## Problems Encountered

Larger pools and dense query expansion alone missed the original definition in the top five. A strict two-source requirement rejected 22 of 42 in-book questions. The selected evidence screen still rejected three answerable questions.

## Solutions Implemented

Retained the 12-candidate reranker as opt-in because 24 candidates gave equivalent measured accuracy with higher latency. Field checks flagged unsupported exact salaries and coordinates.

## Known Limitations and Unresolved Issues

The relevance-plus-field screen rejected 20 of 20 unsupported cases and falsely rejected 3 of 42 answerable cases on this diagnostic set. That is not a general reliability claim.

## Reproduction Commands

Run from `backend/` in a disposable copy with the approved v2 inputs available. These commands regenerate evaluation files at their default paths.

```powershell
./.venv/Scripts/python.exe -m app.cross_encoder --download-model
./.venv/Scripts/python.exe -m app.retrieval_experiment
./.venv/Scripts/python.exe -m app.evidence_evaluation
./.venv/Scripts/python.exe -m pytest -q tests/test_retrieval_experiment.py
```

## Dependencies on Previous and Next Phases

Depends on Phase 8 and the unchanged active v2 index. Phase 8.2 is the next pending milestone for documentation tracking.

## Current Approval Status

Approved by the user. This is the last approved milestone recorded for this documentation baseline.
