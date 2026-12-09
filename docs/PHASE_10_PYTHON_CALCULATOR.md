# Phase 10 — Python calculator

**Status** · Completed, awaiting approval

## Phase Objective

Calculate the supported textbook examples in Python and return reproducible working with verified citations.

## Why This Phase Was Necessary

The assessment requires a correct house-price prediction. Checking the evidence for a formula and executing its arithmetic are separate operations.

## Technologies and Libraries Used

Python's standard-library `Decimal`, existing retrieval and evidence validation, pytest, and PyMuPDF for checking printed page labels during evaluation.

## Technical Explanation of How It Works

The calculator recognizes supported calculation requests and checks that a registered source record passed evidence validation. It checks that the parent record still contains the expected formula or figure legend. A dedicated function then validates inputs, computes the result and returns structured working. The response text is rendered directly from that result.

## Architecture and Data Flow

Question → retrieval and optional reranking → evidence sufficiency → intent detection → verified parent record → Python calculation → rendered answer and citation.

## Implementation Details

- House price in thousands of dollars is `40 + 2.1 × Area − 1.5 × Age`. The answer includes substitution, intermediate terms and the dollar equivalent.
- ROC AUC differences use the values 0.95 for k-NN and 0.86 for logistic regression from the verified figure legend. Unqualified differences are absolute. Explicit direction is supported.
- Citation construction is shared with the Phase 9 answer generator. The calculator takes record IDs and metadata from the approved evidence. Unsupported operations and unverified sources fail closed.

## Important Configuration and Parameters

House area must be expressed in square metres and age in years. Area must be between zero and 1,000,000 m². Age must be between zero and 10,000 years inclusive. Input precision is limited to six decimal places. House-price inputs are required explicitly. There is no API key requirement for this calculation path.

## Input and Output Files

- [Calculator](../backend/app/calculator.py) and [answer integration](../backend/app/answer_generator.py)
- [Calculator tests](../backend/tests/test_calculator.py)
- [Reproducible evaluator](../backend/evaluation/run_calculator_regression.py) and [evaluation report](../backend/evaluation/calculator_report.json)
- Runtime inputs are the existing transcription-v2 retrieval results and complete parent records.

## Actual Results and Statistics

| Case | Result | Verified source |
|---|---|---|
| W01, house price | 179.5 thousand dollars ($179,500) | Section 3.2, PDF page 16, printed page 12 |
| P09, ROC AUC difference | 0.09 AUC units | Figure 5.3.1, PDF page 27, printed page 23 |

Both cases passed under hybrid and 12-candidate cross-encoder retrieval. All four critical unsupported questions were rejected under both strategies. The evaluator recorded zero Gemini calls and confirmed that the approved source assets were unchanged.

## Testing Methodology and Actual Test Results

The full offline suite returned **81 passed, 1 skipped** in 39.63 seconds, with 21 ChromaDB deprecation warnings. The skipped test is the opt-in live Gemini smoke test. The suite includes 28 calculator cases covering valid calculations, missing and invalid inputs, units, unsupported operations, citations and numerical consistency.

The separate offline retrieval evaluation checked 12 case-strategy pairs using a temporary ChromaDB copy. It compared emitted citations with the approved parent records and checked printed labels against the PDF.

## Problems Encountered

Early tests exposed two recognition errors. A sentence-ending period blocked an otherwise valid numeric match, and a conceptual gradient-descent question containing “subtract” was treated as a calculation request.

## Solutions Implemented

Adjusted numeric matching to accept sentence-ending punctuation and refined the intent rules to preserve conceptual questions. Added regression coverage for both cases.

## Known Limitations and Unresolved Issues

Coverage is limited to house-price predictions and differences between the two verified ROC AUC values. The house-price handler requires supported unit wording. The parser recognizes a bounded set of natural-language patterns. This phase did not run a new live Gemini benchmark.

## Reproduction Commands

Run from `backend/` in PowerShell. Copy an existing evaluation report before rerunning the evaluator if you need to retain it as historical evidence.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:PYTHONPATH = '.'
./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider
./.venv/Scripts/python.exe -B evaluation/run_calculator_regression.py
```

## Dependencies on Previous and Next Phases

This phase uses the verified book records, Phase 8.2 evidence validation and the Phase 9 answer generator. Phase 11 will expose the pipeline through the assessment API after approval.

## Current Approval Status

Phase 9 was explicitly approved. Phase 10 is completed and awaiting user approval. Phase 11 is pending.

