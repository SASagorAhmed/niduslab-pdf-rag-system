# Architecture

## Repository layout

- `backend/app/` contains the FastAPI health endpoint, PDF extraction, figure
  processing, chunking, mathematical source extraction, embeddings, indexing
  and retrieval code.
- `backend/data/` contains the supplied reference PDF, reviewed figure
  annotations and the pinned MiniLM tokenizer file.
- `backend/extracted/` and `backend/chunked/` retain original extraction and
  chunking outputs. Corrected active records live at
  `backend/versions/transcription-v2/chunked/`.
- `backend/embeddings/`, `backend/chroma_db/` and `backend/evaluation/` hold
  generated vectors, the persistent index and diagnostics respectively.
- `frontend/` is reserved for the future React application. The assessment can
  be demonstrated with the backend.
- `docs/` is the canonical location for phase documentation.
  [PROJECT_STATUS.md](PROJECT_STATUS.md) indexes all phase documents.

## Verified data flow through Phase 8.1

```mermaid
flowchart LR
    PDF["Reference PDF"] --> EX["Layout-aware extraction"]
    EX --> FV["Figure review and structured math"]
    FV --> CP["Complete source records"]
    CP --> CS["Tokenizer-sized child segments"]
    CS --> V2["Audited transcription-v2"]
    V2 --> EM["Pinned local MiniLM"]
    EM --> DB["Persistent Chroma cosine index"]
    Q["Question"] --> EM
    DB --> R["V2 child retrieval and parent resolution"]
    V2 --> R
    R --> E["Evidence diagnostics"]
```

PyMuPDF preserves text-block geometry and typography. pdfplumber extracts
structured tables using grids verified against the book. Figure descriptions
retain visible labels, axes and relationships, with review notes for
unlabelled details. Formulas retain their supporting text and worked values.
References use the 1-based PDF viewer page; the original printed label is
stored separately. The unnumbered cover has a null printed label in the
source record.

Parents retain complete text and structure. Child segments obey the pinned
256 WordPiece encoder limit, including two special tokens. Content-based
IDs link children to parent records. The independent audit led to five
superscript corrections in v2. Only three parent and three child IDs changed.
The earlier chunks and index artifacts remain available as snapshots.

Document segments and queries use the same pinned MiniLM checkpoint and
normalized 384-dimensional float32 representation. Chroma indexes by cosine
distance. Chroma can slightly renormalize indexed vector components, so each
record also keeps its original vector bytes for exact alignment checks.

The default retriever uses cosine candidates, metadata cues and a small word
overlap bonus. It verifies each returned child and resolves its complete
parent. The 12-candidate cross-encoder can be used as an optional reranker.
Evidence diagnostics distinguish ranking quality from requested-detail
support. Phase 8.2 is pending in the project tracker.

## Planned answer and delivery flow

```mermaid
flowchart LR
    API["Planned POST /ask"] --> R["Retrieve and resolve parent"]
    R --> G{"Evidence supports the request?"}
    G -->|"No"| U["Unsupported response with empty sources"]
    G -->|"Supported calculation"| C["Dedicated Python formula"]
    G -->|"Supported question"| L["Gemini grounded generation"]
    C --> S["Verified answer and citation metadata"]
    L --> S
```

The reference book is the only content source. The planned Gemini adapter
will receive selected evidence and use only verified source IDs. The backend
will construct citations using its own metadata. Dedicated Python functions
will handle supported calculations with validated numbers and units.

The target assessment endpoint accepts a JSON object with `question`. A
response contains `answer` and `sources`; each source contains `section`,
`page`, `type` and `label`. Unsupported questions return an empty source
list. Only the health endpoint is currently part of the approved API surface.

Gemini credentials belong in the backend's local environment. Frontend and
deployment work remain pending. See [project status](PROJECT_STATUS.md) for
approval boundaries.
