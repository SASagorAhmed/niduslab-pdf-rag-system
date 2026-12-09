# Phase 12 — Full testing

**Status** · Planned and pending

## Phase Objective

Evaluate the complete application against the assessment criteria.

## Why This Phase Was Necessary

Component results help isolate faults. End-to-end tests verify the actual reviewer workflow.

## Technologies and Libraries Used

Planned pytest, HTTPX and an annotated assessment dataset.

## Technical Explanation of How It Works

Compare expected answers, citations, arithmetic and unsupported responses with actual API output.

## Architecture and Data Flow

Question fixtures → running backend → answer and source checks → test report.

## Implementation Details

Plan to include all four mandatory questions and at least four each for text, tables, figures, calculations and unsupported questions. Record at least three actual mistakes and causes.

## Important Configuration and Parameters

Measure retrieval, answer, citation, calculation and unsupported-question results separately.

## Input and Output Files

Inputs are the source PDF, fixtures and running app. Planned deliverable is repository-root `TEST_REPORT.md`.

## Actual Results and Statistics

Pending. Prior retrieval and evidence metrics do not establish end-to-end accuracy.

## Testing Methodology and Actual Test Results

Plan recorded runs with actual outputs and reproducible configuration. No Phase 12 results exist.

## Problems Encountered

Test leakage and overfitting to the diagnostic questions are known evaluation risks.

## Solutions Implemented

Pending. Use held-back variants and document measured misses.

## Known Limitations and Unresolved Issues

Reliable end-to-end performance and live provider behavior are unverified.

## Reproduction Commands

Pending. Add the actual full-suite and assessment evaluation commands after implementation.

## Dependencies on Previous and Next Phases

Depends on the completed FastAPI question endpoint. Supports the submission and demo.

## Current Approval Status

Pending. Requires user approval to start.
