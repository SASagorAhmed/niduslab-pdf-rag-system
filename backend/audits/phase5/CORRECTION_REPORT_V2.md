# Transcription v2 correction and synchronization report

## Approved changes

| PDF page | Printed page | Location | Original | Corrected |
|---|---|---|---|---|
| 6 | 2 | Table 1.2.1, second header | Area (m2) | Area (m²) |
| 16 | 12 | Reading a fitted model, example body | 100 m2 | 100 m² |
| 19 | 15 | Coefficient of determination | R2 | R² |
| 19 | 15 | Exercise 3.1 | 70 m2 | 70 m² |
| 19 | 15 | Exercise 3.2 | R2 | R² |

The independent audit checked each superscript against PDF glyph spans. It then
re-ran the original source audit and checked the exact v1-to-v2 delta. The
versioned log lists each old and new parent and segment ID. Three parent IDs
and three segment IDs changed under the existing content-based ID scheme.
All 159 other parent IDs and 174 other segment IDs remained identical.

## Content audit

PASS for the approved transcription changes. The independent audit recorded
158 PASS, zero FAIL, and four NEEDS MANUAL REVIEW. All 112 text records,
321 table cells across 15 tables, four numbered equations, three prose math
relations, and 10 worked examples passed. The 724 meaningful source blocks,
47 retained headers or folios, and 177 segment source and parent links were
accounted for. All 18 figure descriptions were preserved.

The unchanged figure review flags are 3.4.1 (unlabelled sweet-spot coordinate),
5.5.1 (unlabelled exact early-stop epoch), 8.2.1 (unlabelled exact Leaky ReLU
slope), and 9.3.1 (approximate 90% crossing and unlabelled bar values).

## Active vectors and ChromaDB

- All 177 inputs were re-embedded locally with the pinned
  sentence-transformers/all-MiniLM-L6-v2 revision
  1110a243fdf4706b3f48f1d95db1a4f5529b4d41, using the same normalized float32
  configuration with 384 dimensions. Input length was 8 to 255 WordPieces.
- Independent offline regeneration matched all 177 active vectors bitwise.
  All 174 vectors with unchanged segment IDs also matched the original vectors
  bitwise. There were zero missing or nonfinite vectors.
- The verified cosine collection was promoted to the active ChromaDB path. A
  fresh client reopened it and verified 177 exact document, metadata and
  original-vector byte matches and 177 valid parent references. The three old
  IDs are absent from the active index and embedding references. The largest
  numerical change from Chroma cosine normalization was 1.49e-08 per component.
- Pytest passed all 19 tests. ChromaDB emitted its existing deprecation warning
  when inspecting the collection configuration.

## Files

- `backend/versions/transcription-v2/chunked/` holds the corrected record and
  segment files, original block evidence, chunking report, and correction log.
- The active embedding and Chroma reports are under `backend/embeddings/` and
  `backend/chroma_db/`.
- Phase 3 and 4 outputs under `backend/extracted/`, Phase 5 originals under
  `backend/chunked/`, and the PDF were preserved. The inactive v1 embeddings
  and database were archived under `backend/versions/transcription-v1/`.
- `correction_audit_v2.json` and `correction_alignment_v2.json` contain the
  independent results. Phase 8 remains pending.
