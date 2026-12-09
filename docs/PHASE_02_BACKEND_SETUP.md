# Phase 2 — Backend setup

**Status** · Completed and approved

## Phase Objective

Establish the Python environment and verify a minimal FastAPI backend.

## Why This Phase Was Necessary

The ingestion and retrieval steps need a repeatable Windows runtime and separation from the future frontend.

## Technologies and Libraries Used

Python 3.12, FastAPI, Uvicorn, Pydantic, pytest, HTTPX, PyMuPDF, pdfplumber, Sentence Transformers, ChromaDB and google-genai dependencies.

## Technical Explanation of How It Works

`app.main` exposes a health route. HTTPX's FastAPI test client checks the app without requiring a running server.

## Architecture and Data Flow

PowerShell → backend virtual environment → Uvicorn → `GET /health`.

## Implementation Details

Created the Python project scaffold and `.env.example`. The later approved monorepo move put Python code, tests and the environment in `backend/`. Recreated the environment at its new location.

## Important Configuration and Parameters

Use `backend/.venv`. Sentence Transformers is pinned to 5.1.2 and Transformers to 4.57.6. `GEMINI_API_KEY` is a local environment setting for a later phase.

## Input and Output Files

`backend/requirements.txt`, `backend/.env.example`, `backend/app/main.py`, `backend/tests/test_health.py` and root `.gitignore`.

## Actual Results and Statistics

The live health route returned HTTP 200. Both PDF libraries opened the 48-page PDF. A temporary Chroma store saved and retrieved a test vector.

## Testing Methodology and Actual Test Results

`pip check` found no broken requirements. The original Phase 2 run passed one pytest test. The later monorepo migration passed six existing tests and rechecked Uvicorn and Chroma.

## Problems Encountered

Windows blocked a native extension from the initially installed Transformers dependency chain. Virtual environments can contain absolute paths.

## Solutions Implemented

Pinned the compatible versions and removed the incompatible dependency. Created a fresh backend environment for the monorepo and retained the original as an ignored backup.

## Known Limitations and Unresolved Issues

The health smoke test establishes server startup. Chatbot functionality is tracked separately.

## Reproduction Commands

From `backend/` in PowerShell, with the approved inputs available.

```powershell
./.venv/Scripts/python.exe -m pip check
./.venv/Scripts/python.exe -m pytest -q tests/test_health.py
./.venv/Scripts/python.exe -m uvicorn app.main:app
```

## Dependencies on Previous and Next Phases

Depends on the approved architecture. Enables Phase 3 extraction and later FastAPI work.

## Current Approval Status

Approved by the user before Phase 3.
