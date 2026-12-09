# Phase 3 — PDF extraction

**Status** · Completed and approved

## Phase Objective

Extract source text, tables, captions and mathematical content from the 48-page reference book.

## Why This Phase Was Necessary

Accurate retrieval citations depend on preserving layout, row and column associations and PDF page identity.

## Technologies and Libraries Used

PyMuPDF, pdfplumber, Pillow, Python and pytest.

## Technical Explanation of How It Works

Text blocks retain coordinates and typography spans. Edition-specific table grids preserve cells, even with wrapped content or sparse rules. Numbered formulas keep their explanatory text.

## Architecture and Data Flow

Reference PDF → page records, table records, figure catalog, formula/example records, renders and extraction report.

## Implementation Details

Implemented `app/pdf_processor.py` and `app/table_extractor.py`. Stored original blocks alongside normalized transcriptions and verified the mandatory examples.

## Important Configuration and Parameters

The source SHA-256 selects the supported edition. The cover has a null printed label. Citation pages are 1-based viewer pages.

## Input and Output Files

Input `backend/data/Machine_Learning_Essentials.pdf`. Outputs in `backend/extracted/{text,tables,figures,formulas}/` and [extraction_report.json](../backend/extracted/extraction_report.json).

## Actual Results and Statistics

48 pages, 41 section headings, 15 tables, 18 figure locations, four numbered formulas, three prose math relations and 10 worked examples. Six pages had known plain-text layout issues.

## Testing Methodology and Actual Test Results

Compared rendered sources and extracted samples. Six pytest tests passed at the Phase 3 milestone.

## Problems Encountered

Raw extraction flattened superscripts, separated fraction parts and lost diagram connectivity. The confusion matrix also contains a rotated axis label.

## Solutions Implemented

Saved positioned spans, checked equation transcriptions and table layouts, and recorded the verified decision-tree paths. Later v2 corrections restored five superscripts in active searchable text.

## Known Limitations and Unresolved Issues

The grids target this PDF edition. Inline math standalone coverage is partial. Phase 4 reviews the full figure contents.

## Reproduction Commands

From `backend/` in PowerShell, with the approved inputs available.

```powershell
./.venv/Scripts/python.exe -m app.pdf_processor --output scratch/extracted
./.venv/Scripts/python.exe -m pytest -q tests/test_pdf_processor.py
```

## Dependencies on Previous and Next Phases

Depends on Phase 2. Provides the original extraction baseline to Phases 4 and 5.

## Current Approval Status

Approved by the user before Phase 4.
