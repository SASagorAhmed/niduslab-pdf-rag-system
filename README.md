# NidusLab — PDF RAG Assistant

## Overview

**NidusLab** is an evidence-grounded AI PDF textbook assistant built for *Machine Learning Essentials* (48 pages, 15 tables, 18 figures, and worked mathematical examples). Every factual answer is grounded strictly in retrieved textbook evidence with verified 1-based PDF viewer page citations, deterministic Python arithmetic for supported calculations, and explicit abstention when information is absent from the book.

### Main technologies

- **Backend:** Python 3.12, FastAPI, Uvicorn, PyMuPDF, pdfplumber, pinned local MiniLM embeddings (`all-MiniLM-L6-v2`), local cross-encoder reranking (`ms-marco-MiniLM-L6-v2`), persistent ChromaDB (cosine), Google Gemini (`google-genai`), Python `Decimal` calculator, and Aiven MySQL (TLS) for optional anonymous chat history.
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, PDF.js (`react-pdf`) with interactive source-evidence highlighting, inline book figure/table cards, and Playwright browser tests.

### Project structure

- `backend/` — FastAPI assessment API (`app/main.py`: `POST /ask`, `GET /health`), companion UI API (`ui_api.py`), PDF/table/figure extraction, chunking, embeddings, ChromaDB indexing, retrieval, evidence validation, grounded generation, Python calculations, Aiven chat history, and `tests/`.
- `frontend/` — React research workspace (`src/`), local PDF reference reader with evidence highlighting, chat history and export controls, and Playwright end-to-end tests (`tests/`).
- `docs/` — Phase documentation and verification reports indexed by [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Project documentation

Start with [project status and the phase register](PROJECT_STATUS.md) before
working on the next phase. The canonical phase notes are in [docs/](docs/).
See [architecture](ARCHITECTURE.md) for the system flow,
[deployment guide](docs/DEPLOYMENT.md) for production Vercel + cPanel setup,
[changelog](CHANGELOG.md) for the milestone history, and
[AI usage](AI_USAGE.md) for the assessment disclosure.

The approval register is maintained in PROJECT_STATUS.md. The documentation workflow is recorded in AGENTS.md.

The Python API and PDF extraction live in `backend/`. The React research workspace lives in `frontend/`.

From the repository root, run these commands in PowerShell.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-windows.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

Open http://127.0.0.1:8000/health or http://127.0.0.1:8000/docs.
Run the smoke test with `.\.venv\Scripts\python.exe -m pytest -q`.

The reference PDF is in `backend/data/`. The assessment PDF is in the repository root. Keep both available locally.
For the later Gemini integration, copy `backend/.env.example` to `backend/.env` and set
GEMINI_API_KEY locally. The health endpoint requires no key.

## Local research workspace

Start FastAPI from the repository root:

```powershell
Set-Location backend
./.venv/Scripts/python.exe -B -m uvicorn ui_api:app
```

In a separate PowerShell terminal, start the frontend:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. The UI endpoint supplies verified quotes for highlights and keeps the assessment endpoint available. The frontend reads the original PDF through a fixed local route. For a different backend port, set `NIDUS_BACKEND_URL` before starting Vite. For the build and browser tests, see [Phase 12](docs/PHASE_12_FRONTEND_PDF_VIEWER.md).

For permanent chat history, configure the `DB_*` placeholders from
`backend/.env.example` in your local `backend/.env` and use the Aiven CA PEM
file for `DB_CA_CERT_PATH`. Run `./.venv/Scripts/python.exe -B -m app.history_db`
from `backend` to apply the migration before starting `ui_api:app`. The UI
restores history through a secure browser cookie on the same origin. See the
[chat-history phase notes](docs/PHASE_PERMANENT_CHAT_HISTORY.md).

Use the three-dot menu beside a saved chat to rename or delete it, Settings
to clear this browser's history, and Export in the conversation header to
download PDF, TXT, or JSON, copy the whole conversation, or print it.
[Chat management and export details](docs/PHASE_CHAT_MANAGEMENT_EXPORT.md).

Saved chats use the current question plus up to four prior completed turns
to resolve follow-ups. Clarification prompts and replies remain available
after reopening a chat. Book facts still require current verified sources.
[Conversational context details](docs/PHASE_CONVERSATIONAL_CONTEXT.md).

## Agreed implementation requirements

- Preserve the 1-based PDF viewer page and the printed page label separately.
  Store a null printed label where the original page has none. The API source
  `page` always uses the PDF viewer page number required by the assessment.
- Use dedicated Python functions for each supported formula. Validate numeric
  inputs, units, and formula-specific constraints before calculation.
  Never evaluate strings as code or execute model-generated code.

## Phase 3 PDF extraction

From `backend/`, run:

```powershell
.\.venv\Scripts\python.exe -m app.pdf_processor
.\.venv\Scripts\python.exe -m pytest -q
```

The command regenerates the JSON, TXT, and page renders in `backend/extracted/`.
Use `--output` to write a separate copy. The table grids were checked against
the rendered reference and are specific to this PDF's SHA-256. The report
lists plain-text layout issues and figure content requiring manual review.
`pdf_page` is the 1-based source citation page. `printed_page_label` is the
visible folio, or null for the unnumbered cover.

## Phase 4 figure verification

After Phase 3 extraction, run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.figure_verification
```

This combines the reviewed annotations in `data/figure_annotations.json` with
the original figure catalog. It writes `extracted/figures/verified_figures.json`,
a searchable TXT companion, and `extracted/phase4_extraction_report.json`.
The Phase 3 files and report are preserved. Review notes flag details that
the figures do not establish exactly.

In the research workspace, figure and table citations also show original book
visuals beside the answer. Figures use crops of the existing extracted PDF
page renders. Tables use their verified headings and rows when available or a
crop from the original PDF. Click a card to open the cited PDF page. If the
visual is unavailable, the PDF reference remains usable.

## Phase 5 section-aware chunking

Run after Phase 4 from `backend/`.

```powershell
.\.venv\Scripts\python.exe -m app.chunker
```

`chunked/records.jsonl` contains complete citation-ready records.
`chunked/segments.jsonl` contains the searchable inputs with record IDs and
character offsets. `chunked/source_pages.jsonl` preserves original text blocks,
including non-searchable running headers and folios. The report checks exact
block and segment coverage. The Phase 3 and Phase 4 artifacts stay in `extracted/`.

Prose context targets 500 word-pieces with a 600-word-piece ceiling. Section and
PDF page boundaries take priority. Search segments use recursive paragraph,
sentence, line and word boundary selection, with up to 24 WordPieces of overlap
to carry context across a cut. The 256-token MiniLM cap includes two special
tokens. Tables, figures, formulas and worked examples currently fit in one
segment each. An oversized structured record is reported for review.

The local tokenizer is from
https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41
and is checked by SHA-256. Chunking loads the tokenizer only.

## Phase 6 local embeddings

From `backend/`, after preparing the corrected chunk version below:

```powershell
.\.venv\Scripts\python.exe -m app.embeddings --download-model
.\.venv\Scripts\python.exe -m pytest -q
```

Only the pinned model files are downloaded. Later runs can omit
`--download-model` and use the local cache. The shared `LocalEmbedder.encode`
method uses the same CPU float32 normalization, tokenizer and length validation
for document segments and future queries. Inputs over 256 WordPieces including
special tokens are rejected before inference.

`embeddings/vectors.npy` stores one normalized vector per row. The matching
`embeddings/references.jsonl` records the row, segment ID and complete record
ID. `embeddings/embedding_report.json` records hashes, configuration,
verification, timings and storage. This phase leaves ChromaDB untouched.

## Phase 7 persistent cosine index

Run from `backend/` after generating the Phase 6 embeddings.

```powershell
.\.venv\Scripts\python.exe -m app.vector_store --sample-searches
.\.venv\Scripts\python.exe -m pytest -q
```

The collection `machine_learning_essentials` lives in `chroma_db/`. The
command uses existing segment IDs for batched upserts. Pass `--rebuild`
to stage and verify a replacement collection before publishing it. The prior
collection is kept until the replacement passes verification after reopening.
Index writers share a lock.

Chroma's cosine index may renormalize some float32 vectors. Each record also
stores its exact original float32 bytes in `original_vector_f32le` as Base64.
The verifier checks those bytes against `vectors.npy` separately from the
cosine index's numeric tolerance. An empty printed-page label denotes the
unnumbered cover. The original artifacts keep a null label there.

`chroma_db/index_report.json` records persistence and comparison results.
With `--sample-searches`, it also contains the top three source records and
cosine distances for each of five local sample queries. Lower distances
indicate greater similarity.

## Controlled transcription corrections

The original Phase 3 and Phase 4 files remain in `backend/extracted/`, and
the original Phase 5 artifacts remain in `backend/chunked/`. The active
chunk version is `backend/versions/transcription-v2/chunked/`. Its correction
log lists every approved superscript change and the affected IDs. The original
embeddings and index are archived under `backend/versions/transcription-v1/`.
The active embeddings and index remain in `backend/embeddings/` and
`backend/chroma_db/`.

To recreate the corrected chunk version after building the original Phase 5
chunks, run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m app.transcription_corrections
.\.venv\Scripts\python.exe -B audits/phase5/audit_corrections_v2.py new-content-audit.json
```

The correction command creates a new directory. Use `--output` to reproduce
the version elsewhere if the default v2 already exists. Generate embeddings
only after the content audit passes, then use `app.vector_store --rebuild`
when replacing an existing index. The default embedding and indexing commands
resolve the v2 chunk input.

## Phase 8 semantic retrieval

`app.retriever` uses the active transcription-v2 child segments and resolves
each hit to its complete parent. The default ranking is hybrid. It reorders
the first 12 cosine candidates with explicit content-type cues and a small
word-overlap bonus. `top_k`, ranking strategy, a content-type filter, and a
raw cosine-distance cutoff can be supplied per request. The cutoff defaults
to disabled because topical similarity alone does not establish answerability.

From `backend/`, run:

```powershell
.\.venv\Scripts\python.exe -m app.retrieval_evaluation
```

The evaluation makes a temporary copy of the active Chroma index, verifies
input hashes before and after, and writes `evaluation/retrieval_report.json`.
The 38 questions are in `evaluation/retrieval_questions.json`. Recall and MRR
use the 30 answerable questions and their designated source parents. The
other eight questions measure how often a cutoff rejects unsupported queries.
The report includes each question's top five hits, gold rank, and the complete
threshold sweep. This is an in-sample diagnostic evaluation.

## Full system QA

See the [Phase 13 QA report](docs/PHASE_13_FULL_SYSTEM_TESTING.md) for the assessment question set, actual test results, performance measurements and known issues.
