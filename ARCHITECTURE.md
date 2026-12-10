# NidusLab — System Architecture (`ARCHITECTURE.md`)

NidusLab is a strictly book-grounded Retrieval-Augmented Generation (RAG) system built for *Machine Learning Essentials* (48 PDF pages, 15 structured tables, 18 figures, 7 formulas, and 10 worked examples).

---

## 1. Offline Ingestion: From PDF to Persistent Vector Index

```mermaid
flowchart LR
    PDF["Machine_Learning_Essentials.pdf (48 pages)"] --> EX["PyMuPDF + pdfplumber Layout Extraction"]
    EX --> TXT["Text Blocks & Worked Examples"]
    EX --> TBL["15 Structured Tables (Headers + Rows Preserved)"]
    EX --> FIG["18 Vector Figures -> Page Renders + Saved Descriptions"]
    TXT --> PAR["162 Complete Parent Records (Citation-Ready)"]
    TBL --> PAR
    FIG --> PAR
    PAR --> CHK["Section-Aware Chunking (<=256 WordPiece Children)"]
    CHK --> V2["Audited transcription-v2 Snapshot (177 Segments)"]
    V2 --> EMB["Pinned Local MiniLM (all-MiniLM-L6-v2, 384d float32)"]
    EMB --> CHROMA["Persistent ChromaDB Cosine Index (177 Vectors)"]
```

### Key Design Decisions
- **Complete parent records + small search children:** Tables, figures, formulas, and worked examples are never split in half. Search operates on 177 child segments capped to MiniLM's 256-WordPiece limit; every retrieved child resolves back to its complete, citation-ready parent record (162 parents total).
- **1-based PDF viewer page vs printed folio:** Every record preserves `pdf_page` (1–48, used in all API citations) separately from `printed_page_label` (which differs by a +4 cover/front-matter offset and is `null` on the cover).
- **Searchable figures without requiring a runtime vision model:** Because the 18 figures are vector-drawn directly on the PDF canvas, each figure was visually verified against rendered page images and stored with its number, caption, axes, labels, and uncertainty notes in `backend/data/figure_annotations.json` and `backend/extracted/figures/verified_figures.json`.
- **Audited `transcription-v2` corpus:** Five superscripts flattened during initial text extraction were corrected in a versioned snapshot (`backend/versions/transcription-v2/chunked/`) while preserving original snapshots and verifying exact original float32 vector bytes (`original_vector_f32le`) across all 177 ChromaDB records.

---

## 2. Live Question Answering: From Query to Verified Answer

```mermaid
flowchart TD
    Q["User Question (POST /ask or Companion UI)"] --> VAL["Input Validation (Empty / Length <=256 WordPieces)"]
    VAL --> RET["Hybrid Search (ChromaDB Cosine + Lexical Overlap) + 12-Candidate Cross-Encoder Reranker"]
    RET --> GATE{"Evidence Sufficiency Gate (Server-Side)"}
    GATE -->|"Unsupported / Missing Exact Detail"| IDK["Abstain: I don't know... (sources: [])"]
    GATE -->|"Supported Textbook Formula / Tree"| CALC["Deterministic Python Decimal Calculator (0 LLM Math)"]
    GATE -->|"Supported Book Question"| GEM["Gemini Structured Excerpt Generation (book_evidence Only)"]
    CALC --> VER["Server Quote, Number & Citation Verification"]
    GEM --> VER
    VER -->|"Verified"| OUT["JSON Response: answer + verified sources (section, page, type, label)"]
    VER -->|"Unverified Citation / Number"| RETRY["1x Bounded Correction Retry -> Re-verify or HTTP 502"]
```

### How Grounding & Safety Are Enforced
1. **No LLM arithmetic (`backend/app/calculator.py`):** Supported calculations (house-price model, loan decision tree, gradient descent Equation 2.3.1, linear model Equation 3.1.1, sigmoid Equation 4.1.1, odds/log-odds, RMSE, ROC AUC difference, and Table 5.3.2 classification metrics) run in dedicated, validated Python `Decimal` functions — never via LLM math or `eval()`.
2. **Server-owned excerpt & citation verification (`backend/app/answer_generator.py`, `backend/app/main.py`):** Gemini selects `(source_id, excerpt_id)` pairs from server-provided `book_evidence`. Python reconstructs exact verbatim quotes from the parent text, verifies every printed number (including `($1000)` table-header unit scaling), checks approximation qualifiers on rounded values, rejects invented citations, and projects only the four assessment fields (`section`, `page`, `type`, `label`) onto `POST /ask`.
3. **Strict book-only abstention:** Questions outside the book or requesting unlabelled chart values fail the evidence gate before Gemini is called, returning `"I don't know. This information is not available in the provided book."` with `sources: []`.
4. **Companion UI conversation context (`backend/ui_api.py`, `backend/app/chat_intent.py`):** Optional multi-turn web chat sends up to the 5 most recent chronological Q&A turn pairs from the active conversation only (strictly isolated per conversation ID), merges previously verified parent chunks with fresh Hybrid + Cross-Encoder retrieval after the evidence gate passes, and always requires verified book citations.

---

## 3. Production & Local Deployment Architecture

```mermaid
flowchart LR
    USER["User / Evaluator Browser or API Client"] -->|"HTTPS (SPA)"| VERCEL["Vercel Frontend (React + Vite + PDF.js)"]
    USER -->|"POST /ask or /docs"| CPANEL["cPanel LiteSpeed lswsgi (backend/wsgi_app.py -> FastAPI)"]
    VERCEL -->|"CORS + Credentials + X-Nidus-Device"| CPANEL
    CPANEL -->|"CoW Preloaded RAM"| ML["MiniLM + Cross-Encoder + BoundedLRU Caches"]
    CPANEL -->|"Persistent NVMe"| STORE["ChromaDB + PDF + Verified Figures"]
    CPANEL -->|"localhost:3306 Pooled"| MYSQL["cPanel MySQL (5 Tables: Anonymous History)"]
    CPANEL -->|"HTTPS API"| GEMINI["Google Gemini API"]
```

### Repository Layout
- `backend/app/` — FastAPI assessment API (`main.py`: `POST /ask`, `GET /health`, `GET /`), PDF/table/figure extraction, chunking, embeddings, ChromaDB store, hybrid + cross-encoder retriever, evidence gate, grounded Gemini client, Python `Decimal` calculator, chat intent router, MySQL history store, PDF chat exporter, and security middleware.
- `backend/ui_api.py` & `backend/wsgi_app.py` — Companion UI API (inherits `POST /ask` unchanged) and cPanel Phusion Passenger / LiteSpeed WSGI-to-ASGI adapter with fork-safe Copy-on-Write model preloading.
- `backend/data/`, `backend/versions/transcription-v2/`, `backend/chroma_db/` — Reference metadata, saved figure annotations, audited chunks, and persistent ChromaDB index.
- `frontend/` — React + TypeScript + Vite research workspace with embedded PDF.js viewer, evidence highlighting, inline book table/figure cards, Light/Dark theme, live pipeline timing trace, and dual-layer anonymous device sync.
- `docs/` — Phase documentation, audits, and [Vercel + cPanel deployment guide](docs/DEPLOYMENT.md).
