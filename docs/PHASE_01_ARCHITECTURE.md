# Phase 1 — Architecture

**Status** · Completed and approved

## Phase Objective

Inspect the assessment and reference book, verify the four examples, and plan a citation-grounded PDF chatbot.

## Why This Phase Was Necessary

The PDF is the only chatbot knowledge source. The assessment requires text, tables, figures and math to be handled together with precise source citations.

## Technologies and Libraries Used

PDFium and pypdf were used for inspection. Python, FastAPI, PyMuPDF, pdfplumber, MiniLM, ChromaDB and Gemini were selected for the design.

## Technical Explanation of How It Works

RAG first retrieves relevant book evidence. A later answer component will use the retrieved complete records and their metadata. Python will handle calculations with validated inputs.

## Architecture and Data Flow

PDF → verified source records → searchable segments → local vectors → persistent index → retrieval → evidence check → planned answers and citations.

## Implementation Details

Read all four assessment pages and rendered the reference layout. Verified the table rows, tree branches and worked formula against the source pages.

## Important Configuration and Parameters

Use 1-based PDF viewer pages for citations. Preserve visible printed labels separately. Target 400–600 word-pieces of prose context, with shorter embedding inputs.

## Input and Output Files

Read `NidusLab_AI_Software_Engineer_Intern_Task.pdf` and `backend/data/Machine_Learning_Essentials.pdf`. The current pipeline diagram is in [ARCHITECTURE.md](../ARCHITECTURE.md).

## Actual Results and Statistics

Reference book has 48 pages. Verified k-NN and Kernel SVM on page 47, rejection for the loan scenario on page 33, $179,500 on page 16, and the Ridge/Lasso distinction on page 18.

## Testing Methodology and Actual Test Results

Compared the four assessment examples to original rendered pages and text. This design phase had no automated backend test.

## Problems Encountered

Printed pages differ from PDF viewer pages. Extracting just the tree's text loses its arrows. MiniLM truncates long inputs.

## Solutions Implemented

Record both page number forms, verify diagram relationships visually, and keep complete parents separate from smaller searchable segments.

## Known Limitations and Unresolved Issues

Phase 1 established the design. End-to-end behavior required the later implementation phases.

## Reproduction Commands

Open both original PDFs. Inspect viewer pages 16, 18, 33 and 47. Cross-check the four examples against page 1 of the assessment.

## Dependencies on Previous and Next Phases

No previous implementation. The approved design guided backend setup and extraction.

## Current Approval Status

Approved by the user before Phase 2.
