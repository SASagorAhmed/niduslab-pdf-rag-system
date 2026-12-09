# Phase 4 — Figure verification

**Status** · Completed and approved

## Phase Objective

Create visually verified searchable descriptions for all 18 figures and audit source metadata.

## Why This Phase Was Necessary

Captions alone can omit graph values, diagram paths, labels and relationships needed to answer questions.

## Technologies and Libraries Used

PyMuPDF, rendered PDF review, Python, JSON and pytest.

## Technical Explanation of How It Works

Each annotation joins visual observations to the original figure catalog by figure label. Descriptions preserve visible relationships and mark uncertain details.

## Architecture and Data Flow

Original catalog + reviewed annotations → verified JSON/TXT → separate Phase 4 report.

## Implementation Details

Implemented `app/figure_verification.py` and `data/figure_annotations.json`. Preserved the four verified loan-tree paths from Phase 3.

## Important Configuration and Parameters

Each figure has viewer page, printed label, section, label, caption and applicable axes, legends or relationships. Details that are unprinted or approximate remain flagged.

## Input and Output Files

Inputs in `backend/extracted/` and `backend/data/figure_annotations.json`. Outputs include `verified_figures.json`, `verified_figures.txt` and [phase4_extraction_report.json](../backend/extracted/phase4_extraction_report.json).

## Actual Results and Statistics

18 of 18 figures were reviewed. Metadata was complete for 18 figures, 15 tables, four formulas and 10 examples. All 140 Phase 3 output files were preserved.

## Testing Methodology and Actual Test Results

Compared rendered artwork and captions. Automated tests covered metadata, IDs, verified paths and review notes. Nine tests passed at the Phase 4 milestone.

## Problems Encountered

Figures 3.4.1, 5.5.1, 8.2.1 and 9.3.1 contain detail that is unlabelled or approximate.

## Solutions Implemented

Recorded the limits on sweet-spot coordinates, early-stop epoch, Leaky ReLU slope and PCA bar or crossing precision.

## Known Limitations and Unresolved Issues

Those four flags remain relevant to later evidence validation.

## Reproduction Commands

From `backend/` in PowerShell, with the approved inputs available.

```powershell
./.venv/Scripts/python.exe -m app.figure_verification --extracted scratch/extracted
```

## Dependencies on Previous and Next Phases

Depends on Phase 3 extraction in the chosen output folder. Supplies figure text and locations to Phase 5.

## Current Approval Status

Approved by the user before Phase 5.
