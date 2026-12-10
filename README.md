# NidusLab — Evidence-Grounded PDF RAG Assistant

**NidusLab** is an evidence-grounded AI textbook assistant built for *Machine Learning Essentials* (48 pages, 9 chapters + Appendix; 15 tables, 18 figures, 7 formulas, and 10 worked examples). Every factual answer is grounded strictly in retrieved textbook evidence with verified 1-based PDF viewer page citations (1–48), deterministic Python `Decimal` arithmetic for textbook calculations, explicit `"I don't know"` abstention when information is absent, and an interactive React + PDF.js research workspace.

---

## Live Global Deployment & Quick Links

| Service | Live URL | Purpose |
|---|---|---|
| **Web Workspace (Vercel)** | [https://niduslabai.vercel.app](https://niduslabai.vercel.app) | Interactive chat UI, embedded PDF.js reader with quote highlights, inline table/figure cards, Light/Dark theme, synced anonymous history, and PDF/TXT/JSON export |
| **Interactive `POST /ask` Tester (Swagger)** | [https://nidusapi.hpcalumniassociation.com/docs#/default/ask_ask_post](https://nidusapi.hpcalumniassociation.com/docs#/default/ask_ask_post) | Clickable browser UI to test `POST /ask` interactively without `curl` or Postman |
| **Assessment API (`POST`-Only Endpoint)** | `POST https://nidusapi.hpcalumniassociation.com/ask` | Accepts HTTP `POST` JSON only (`{"question": "..."}` → `{"answer", "sources"}`); call via `curl`, Postman, Python, or Swagger UI (direct browser `GET` returns `405`) |
| **Health & Build Marker (`GET`)** | [https://nidusapi.hpcalumniassociation.com/health](https://nidusapi.hpcalumniassociation.com/health) & [root `/`](https://nidusapi.hpcalumniassociation.com/) | Health check and live deployed build number |

### Live Frontend Workspace Preview ([niduslabai.vercel.app](https://niduslabai.vercel.app))

| Structured Table Retrieval + Highlighted PDF Reader | Inline Table Columns, Suggested Follow-Ups & Synced History |
|---|---|
| ![NidusLab Live Workspace — Table A.1.1 & Highlighted PDF Reader](docs/screenshots/frontend-1.png) | ![NidusLab Live Workspace — Full Structured Table & Suggested Questions](docs/screenshots/frontend-2.png) |
| **Verbatim Book Passages (`WHAT THE BOOK SAYS`) + Reader** | **Inline Textbook Figure (`Figure 3.4.1`) + Multi-Source Citations** |
| ![NidusLab Live Workspace — Verbatim Passages & Definition 3.4.1](docs/screenshots/frontend-3.png) | ![NidusLab Live Workspace — Inline Figure 3.4.1 & Related Topics](docs/screenshots/frontend-4.png) |

### Required Submission Documents
- **[ARCHITECTURE.md](ARCHITECTURE.md)** — End-to-end Mermaid diagrams & data flow (PDF → chunks → index → verified answer → production deployment)
- **[TEST_REPORT.md](TEST_REPORT.md)** — 20 verified `POST /ask` test questions grouped by type (4 text, 4 tables, 4 figures, 4 calculations, 4 out-of-book), measured results (`20/20` live, `245` pytest), and 5 genuine mistakes with root causes & fixes
- **[AI_USAGE.md](AI_USAGE.md)** — Honest AI usage disclosure (tools used, human vs. AI responsibilities, rejected AI ideas, and AI mistakes caught during testing)
- **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)** — Complete Vercel + cPanel NVMe + MySQL production deployment guide
- **[PROJECT_STATUS.md](PROJECT_STATUS.md)** & **[CHANGELOG.md](CHANGELOG.md)** — Milestone register and full engineering log

---

## How to Call the Assessment API (`POST /ask`)

The assessment endpoint is **HTTP `POST` only** (`POST /ask`, served identically on **local** `POST http://127.0.0.1:8000/ask` and **global** `POST https://nidusapi.hpcalumniassociation.com/ask`). To test it in a browser without `curl` or Postman, open the interactive Swagger UI directly at [https://nidusapi.hpcalumniassociation.com/docs#/default/ask_ask_post](https://nidusapi.hpcalumniassociation.com/docs#/default/ask_ask_post) (or locally `http://127.0.0.1:8000/docs#/default/ask_ask_post`):

- **Request:** `{"question": "your question here"}`
- **Response:**
  ```json
  {
    "answer": "For an income above 40k, the decision tree checks whether the debt ratio is above 0.45, and since a debt ratio of 0.5 is above 0.45, the loan path leads to Reject.",
    "sources": [
      {
        "section": "7.1 Decision Trees",
        "page": 33,
        "type": "figure",
        "label": "Figure 7.1.1"
      }
    ]
  }
  ```
- `page`: 1-based PDF viewer page (`1–48`)
- `type`: `text`, `table`, `figure`, or `formula`
- `label`: Table/Figure identifier (e.g. `Figure 7.1.1`, `Table A.1.1`) or `""`
- Unsupported / out-of-book questions return `"I don't know. This information is not available in the provided book."` with `"sources": []`.
- Validation & error handling: empty/invalid/over-256-token inputs → `HTTP 422`; Gemini provider/verification failures → `HTTP 502`; missing/unreadable local index/files → `HTTP 503`.

### Quick API Test Commands (Global or Local)

**`curl` (Linux / macOS / Git Bash):**
```bash
# Global (replace with http://127.0.0.1:8000/ask for local)
curl -X POST https://nidusapi.hpcalumniassociation.com/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Loan tree: income above 40k, debt ratio 0.5. Approve?"}'
```

**Windows PowerShell:**
```powershell
# Local (replace with https://nidusapi.hpcalumniassociation.com/ask for global)
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/ask" `
  -ContentType "application/json" `
  -Body '{"question":"House-price model: 70 m², 5 years old. Price?"}' | ConvertTo-Json -Depth 5
```

### Live `POST /ask` API Verification (Global cPanel & Local FastAPI)

| Global Production (`POST https://nidusapi.hpcalumniassociation.com/ask` via `/docs#/default/ask_ask_post`) | Local FastAPI (`POST http://127.0.0.1:8000/ask` via `/docs#/default/ask_ask_post`) |
|---|---|
| ![Global cPanel POST /ask 200 OK — Figure 7.1.1](docs/screenshots/api-global-post-ask.png) | ![Local FastAPI POST /ask 200 OK — Figure 7.1.1](docs/screenshots/api-local-post-ask.png) |

---

## Running Locally (Step-by-Step)

### Prerequisites
- Python **3.12** (recommended; 3.11+ supported)
- Node.js **20+** (only needed if running the React frontend)
- A Google Gemini API key (`GEMINI_API_KEY`)
- Place the reference textbook PDF at `backend/data/Machine_Learning_Essentials.pdf` (not committed to Git)

### 1. Configure Environment Variables
Copy the placeholder template and add your local Gemini key (never commit `backend/.env`):
```powershell
Copy-Item backend\.env.example backend\.env
```
Minimum required in `backend/.env`:
```ini
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```
*(Optional `DB_*` fields enable persistent MySQL chat history for the companion web UI; `POST /ask` and `GET /health` work without any database.)*

### 2. Install Backend Dependencies & Start FastAPI

**Windows (PowerShell):**
```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-windows.txt

# Option A: Core assessment API only (POST /ask, GET /health, GET /)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Option B: Full API including companion UI routes, book visuals & history (also exposes POST /ask unchanged)
.\.venv\Scripts\python.exe -m uvicorn ui_api:app --host 127.0.0.1 --port 8000
```

**Linux / macOS:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **`http://127.0.0.1:8000/docs`** (Swagger UI) or **`http://127.0.0.1:8000/health`**.

### 3. Start the Local React Frontend (Optional Bonus Workspace)
In a second terminal:
```powershell
Set-Location frontend
npm ci
npm run dev
```
Open **`http://127.0.0.1:5173`**. By default Vite proxies `/ask`, `/ui/*`, and `/reference/*` to `http://127.0.0.1:8000`. For a custom backend URL (such as Vercel → cPanel), set `VITE_API_BASE_URL` (see `frontend/.env.example` and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)).

### 4. Run Automated Tests
```powershell
# Backend test suite (245 offline tests, 0 failures)
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q

# Frontend production build check
Set-Location ..\frontend
npm run build
```

---

## Main Engineering Choices (Tables, Figures, Chunks, Search & Maths)

1. **Tables (`pdfplumber` + Structured Preservation):**
   - All **15 tables** are extracted using grid-verified `pdfplumber` parsing so column headers, row labels, axis labels (e.g., confusion matrix `Table 5.3.1`), and unit scales (e.g., `($1000)` in `Table 1.2.1`) stay structurally intact instead of being flattened into one line.
   - Each table stays as one complete, unsplit parent record with its `Table X.Y.Z` label, caption, section, and 1-based PDF page. Exact cell lookups (`backend/app/table_evidence.py`) and structured table JSON are provided to Gemini during synthesis.

2. **Figures (Searchable Without Requiring a Vision Model at Runtime):**
   - All **18 figures** in `Machine_Learning_Essentials.pdf` are vector-drawn directly onto the PDF canvas rather than embedded image files.
   - During ingestion, each figure page was rendered via PyMuPDF (`backend/app/pdf_processor.py`), visually audited against the PDF, and combined with its caption, section, axes, labels, decision paths (e.g., `Figure 7.1.1` loan tree), and uncertainty flags into saved searchable descriptions committed in `backend/data/figure_annotations.json` (`backend/app/figure_verification.py`).
   - Reviewers can run the full tool immediately **without needing a vision model** or re-running image captioning. In the companion UI, cropped renders of the original figure pages display inline beside answers and link directly to the cited PDF page.

3. **Section-Aware Chunking (`transcription-v2`):**
   - Uses a two-level parent/child design (`backend/app/chunker.py`): **162 complete parent records** (citation-ready) linked to **177 searchable child segments** strictly bounded to MiniLM's **256-WordPiece** limit (including special tokens) with up to 24 WordPieces of overlap for prose.
   - **Tables, figures, formulas, and worked examples are never cut in half.**
   - A visual audit caught 5 flattened superscripts in the first extraction; those were fixed in a versioned snapshot (`backend/versions/transcription-v2/chunked/`) while keeping original snapshots preserved.

4. **Embeddings & Hybrid + Cross-Encoder Search:**
   - Both document segments and queries use the exact same pinned local CPU embedder (`sentence-transformers/all-MiniLM-L6-v2`, 384d normalized float32, SHA-256 verified) indexed in persistent **ChromaDB** (cosine space, storing original float32 bytes for exact verification).
   - Retrieval combines ChromaDB cosine similarity + metadata/lexical overlap (**Hybrid Search**) followed by a local **12-candidate Cross-Encoder reranker** (`cross-encoder/ms-marco-MiniLM-L6-v2`), bringing 42-question Recall@5 to **100%** (MRR **0.9127**).

5. **Maths in Python (Never LLM Arithmetic or `eval()`):**
   - Supported textbook calculations (`backend/app/calculator.py`) execute in dedicated, input-validated Python `Decimal` functions — showing the sourced formula, substitution, step-by-step working, exact result with units, and verified book citation:
     - House-price linear model (`Section 3.2`, p. 16)
     - Loan decision tree (`Figure 7.1.1`, p. 33)
     - Gradient descent update (Eq. `2.3.1`, p. 13)
     - General linear model (Eq. `3.1.1`, p. 15)
     - Sigmoid function (Eq. `4.1.1`, p. 20) & Odds / Log-odds (p. 20)
     - RMSE (p. 18), ROC AUC difference (`Figure 5.3.1`, p. 27), and Classification metrics (`Table 5.3.2`, p. 26: recall, precision, accuracy, specificity, F1).

6. **Strict Grounding, `"I don't know"`, False-Premise Correction & Multi-Turn Context:**
   - A server-side **evidence sufficiency gate** blocks unsupported and unlabelled-detail requests before Gemini is called.
   - Gemini (`gemini-3.5-flash-lite`) outputs structured JSON referencing server-owned `(source_id, excerpt_id)` pairs; Python reconstructs verbatim quotes, verifies numbers and approximation qualifiers, and rejects any unverified citation.
   - Companion chat supports up to the **5 most recent chronological Q&A turn pairs** isolated per conversation ID, dual-layer anonymous device sync (HttpOnly cookie + first-party `localStorage` + `X-Nidus-Device` header with user consent), and real measured per-stage timing traces (`pipeline_trace`).

---

## What Does Not Work Well Yet (Honest Limitations)

1. **Unlabelled numerical coordinates inside plots:** Figures 3.4.1, 5.5.1, 8.2.1, and 9.3.1 contain curves without printed tick values for every point (e.g., exact negative-side slope of Leaky ReLU in Figure 8.2.1). The system intentionally refuses to guess those unprinted numbers.
2. **External Gemini API availability & free-tier quota:** Non-calculator conceptual answers rely on Gemini (`gemini-3.5-flash-lite`). Free-tier keys have daily request limits (500 RPD) and occasional `503`/transport hiccups; the client uses bounded retries for transient socket/5xx failures and fast-fails on daily quota limits without wasted retries.
3. **Calculator scope is intentionally bounded to textbook formulas:** Arbitrary arithmetic outside the textbook's explicit formulas/worked models is refused rather than evaluated dynamically, preventing hallucinated formulas or unsafe `eval()`.
4. **Shared cPanel hosting cold boots & firewall sensitivity:** On `2 GB` RAM / `0.5` CPU shared hosting, a cold worker restart takes ~20–25 s before preloaded Copy-on-Write workers serve warm requests in `<50 ms` (mitigated via `wsgi_app.py` master preloading and a 1-minute `/health` cron). High-frequency automated bursts from a single IP can occasionally trigger shared hosting firewalls (Imunify360/ModSecurity).
5. **Visual PDF text highlights on diagrams:** Text and table quotes highlight directly on the PDF.js text layer; purely vector-drawn figure descriptions open the exact PDF page and show the cropped figure card rather than highlighting nonexistent PDF text spans.

---

## Reproducing Offline Ingestion & Evaluation Pipelines (Optional)

All pre-built verified artifacts (`transcription-v2`, saved figure annotations, 177 embeddings, and persistent ChromaDB index) are ready to run out of the box. If you wish to reproduce individual offline stages from `backend/`:

```powershell
# Phase 3: PDF text, tables & page renders
.\.venv\Scripts\python.exe -m app.pdf_processor

# Phase 4: Merge reviewed figure descriptions
.\.venv\Scripts\python.exe -m app.figure_verification

# Phase 5: Section-aware chunking + audited v2 corrections
.\.venv\Scripts\python.exe -m app.chunker
.\.venv\Scripts\python.exe -m app.transcription_corrections

# Phase 6 & 7: Pinned local MiniLM embeddings + persistent ChromaDB cosine index
.\.venv\Scripts\python.exe -m app.embeddings --download-model
.\.venv\Scripts\python.exe -m app.vector_store --sample-searches

# Phase 8: Retrieval evaluation report
.\.venv\Scripts\python.exe -m app.retrieval_evaluation

# Optional cPanel / local MySQL schema migration (for companion chat history)
.\.venv\Scripts\python.exe -m app.history_db
```
