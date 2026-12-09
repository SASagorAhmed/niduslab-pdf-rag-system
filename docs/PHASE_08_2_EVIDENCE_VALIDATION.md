# Phase 8.2 — Evidence validation

**Status** · Completed and approved

## Phase Objective

Audit why answerable questions can be rejected even when retrieval finds their designated source.

## Why This Phase Was Necessary

Relevance ranking and answer sufficiency are separate decisions. A single parent can contain enough evidence to answer a question.

## Technologies and Libraries Used

Used the Python retrieval tools, the optional local 12-candidate cross-encoder and local evaluation fixtures.

## Technical Explanation of How It Works

Compared the prior relevance gate with direct checks for a definition, a contrast within one parent, or the requested operator in an equation.

## Architecture and Data Flow

Active v2 retrieval → complete parent → requested-evidence check → an accept or reject decision with reasons.

## Implementation Details

All three previously rejected questions retrieved the correct parent first. Their relevance logits failed the earlier cutoff. Parent-level checks recovered the overfitting definition, the parameter contrast, and the gradient equation.

## Important Configuration and Parameters

Keep active v2 immutable. Separate retrieval from evidence metrics. Report false acceptance and false rejection individually.

## Input and Output Files

Use the Phase 8 and 8.1 datasets and reports as baseline. Existing [historical 8.2 research artifact](../backend/evaluation/PHASE_8_2_REPORT.md) is retained as evidence for review.

## Actual Results and Statistics

In the 78-question audit, false rejections fell from 3/42 to 0/42 and false acceptances from 13/36 to 1/36. The correct sources all appeared in the top three.

## Testing Methodology and Actual Test Results

The Phase 8.2 suite passed 35 tests. The comparison used identical retrieved parents for both policies.

## Problems Encountered

Phase 8.1 found three false rejections despite retrieving the designated parent. Unsupported exact values can still look relevant.

## Solutions Implemented

Added direct-evidence checks and separate validation of numeric values requested for each split. A directly supported single parent can pass.

## Known Limitations and Unresolved Issues

The Phase 8.2 audit exposed a false acceptance for unpublished Gaussian mixture initialization values. Phase 9 adds a local guard for those requests. Neither diagnostic set establishes general reliability.

## Reproduction Commands

Run `./.venv/Scripts/python.exe -B -m app.evidence_audit_8_2` from the backend of a disposable copy to preserve the original benchmark.

## Dependencies on Previous and Next Phases

Depends on Phase 8.1. Supplies the evidence gate for Phase 9.

## Current Approval Status

Explicitly approved by the user before Phase 9.
