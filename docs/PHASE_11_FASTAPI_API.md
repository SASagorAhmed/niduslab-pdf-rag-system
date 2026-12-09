# Phase 11 — FastAPI question API

**Status** · Completed, awaiting approval

## Phase Objective

Expose the verified transcription-v2 answer pipeline through the assessment's FastAPI contract.

## Why This Phase Was Necessary

Assessment reviewers need a callable API that handles questions, verified sources, calculations, unsupported requests and failures consistently.

## Technologies and Libraries Used

FastAPI lifespan and Swagger, Pydantic strict models, Uvicorn, the existing MiniLM and ChromaDB retriever, the existing optional 12-candidate cross-encoder, the Google GenAI SDK and Python Decimal.

## Technical Explanation of How It Works

On startup each app process makes a temporary working copy of the approved persistent Chroma index. One MiniLM embedder, one Chroma client and, when enabled, one cross-encoder are reused across requests. The Gemini SDK client is opened and model-checked on the first request that needs it, reused, and closed on shutdown. The lifespan also closes Chroma before removing the working copy.

## Architecture and Data Flow

Question JSON → strict Pydantic validation → query embedding → local retrieval and optional reranking → evidence sufficiency → calculation intent → Python or grounded Gemini response → corpus and quotation checks → public JSON.

## Implementation Details

- `GET /health` returns `{"status":"ok"}` after local startup. Swagger is at `/docs` and the schema at `/openapi.json`.
- `POST /ask` accepts `{"question":"text"}`. A successful response has only `answer` and `sources`. Every source has exactly `section`, `page`, `type`, `label`. The page is the 1-based PDF viewer page. The type is text, table, figure or formula, with an empty label except for figures and tables.
- The adapter compares source IDs, metadata and supporting quotes against active parent records. Internal references retain book title, printed page, source ID and supporting quotes. The public projection removes these fields and deduplicates identical citations.
- Unsupported questions return the canonical “I don't know” answer with no sources. Supported calculations display verified working and results and never call Gemini. Missing or invalid calculation inputs receive guidance with empty sources.
- Invalid requests receive HTTP 422, provider errors and unverified answers 502, retrieval failures 503, and unexpected failures 500. Errors contain sanitized messages.

## Important Configuration and Parameters

`NIDUS_CROSS_ENCODER=0` selects hybrid-only retrieval. The API enables 12-candidate reranking by default because the mandatory Ridge source table was absent from the hybrid-only evidence. Keep Gemini credentials in the existing backend environment configuration. The API accepts at most 4096 characters and 256 MiniLM word-pieces including special tokens.

## Input and Output Files

- [API and response models](../backend/app/main.py), [timing hooks](../backend/app/timing.py), and [API tests](../backend/tests/test_ask_api.py).
- Existing transcription-v2 parents, child records, vectors and persistent Chroma collection remain the runtime inputs. No frontend, deployment or public PDF endpoint was added.

## Actual Results and Statistics

| Check | Result |
|---|---|
| Uvicorn health and Swagger | Health returned status ok and Swagger returned HTTP 200 |
| W01 house price | $179,500, PDF page 16, printed page 12 retained internally |
| P09 ROC difference | 0.09 AUC units, PDF page 27, Figure 5.3.1 |
| Table and figure examples | k-NN and Kernel SVM on page 47. Reject on page 33 |
| Corpus verification | 177 unique records, 177 exact original vectors, 177 matching documents and metadata, and 177 valid parent references |

On the Windows development machine, the recorded standalone Uvicorn calculation run measured startup at 11,085.92 ms, embedding at 37.24 ms, retrieval at 660.06 ms including 604.26 ms of reranking, Python calculation at 0.62 ms, and application request handling at 675.40 ms. The Uvicorn process working set was 692.71 MiB after the request. The persistent index occupied 2.94 MiB. One successful live Table A.1.1 request measured 2,181.83 ms for Gemini including first-use setup and 2,980.18 ms for application request handling. Timings are individual observations. Retrieval includes embedding and reranking. Timed request handling excludes client transport and JSON body validation.

## Testing Methodology and Actual Test Results

- Full offline regression after the lifecycle fix: **109 passed, 4 opt-in tests skipped**, 24 Chroma configuration deprecation warnings. The 28 new offline API tests use real MiniLM, a copy of the persistent index, the existing retrieval and evidence logic, and a replayed Gemini double. API checks covered text, table, figure, formula, calculations, unsupported input, false premises, multi-source and duplicate citations, provider failures and sanitized errors.
- The final opt-in live run passed **4/4** in 29.58 seconds. Three requests used the actual FastAPI-to-Gemini path (Table A.1.1, Figure 7.1.1 and explicit Table 3.5.1), plus the separate SDK smoke test. The original Ridge wording also returned both page 17 prose and the page 18 table in an earlier live run.
- Protected artifact verification compared SHA-256 before and after the final offline run across **212 files** and detected zero changes during that run. Chroma's collection was independently verified against all 177 expected records after the early SQLite access described below.


### Focused ChromaDB integrity follow-up

Compared the current index with the [Phase 10 calculator baseline](../backend/evaluation/calculator_report.json), [historical artifact hashes](../backend/evaluation/retrieval_report.json), and [index report](../backend/chroma_db/index_report.json). Phase 10 recorded unchanged source artifacts during its run and both expected calculation results. Fourteen of the 15 historical artifact hashes still match, including every HNSW file, the corrected records and segments, and the embedding files. The sole difference is the SQLite hash.

- Historical SQLite SHA-256 was `5074726788c311ac114671579025ba8c59feb83d6e71f0f586f6c7ad932db3df`. The current SHA-256 is `11939a8c650817e527be2bb74d62e3fcbbedfe4f83ad80f58a5a442dd7c96219`.
- Reproduced the write on a byte-identical disposable copy with ChromaDB 1.5.9. Compared every SQLite table before and after each stage. Constructing `PersistentClient` appended `(9, 1)` to Chroma's internal `acquire_write` table, which had eight rows before opening. No other table changed. Collection open, count, full read, vector query and close produced no further file changes. This establishes how client initialization can change the file without changing collection content. A historical v2 SQLite image with the earlier hash was unavailable, so the original byte-level difference could not be replayed exactly.
- Reopened the canonical SQLite file in immutable read-only mode. `PRAGMA integrity_check` returned `ok`. Canonical full-text searches found 12 hits for “overfitting”, two for “kernel svm” and one for “debt ratio”. The foreign-key diagnostic flagged two segment rows because the schema declares a reference to singular `collection`. Both rows resolve to valid IDs in the actual `collections` table. This diagnostic is separate from corpus parent links.
- Independently reopened a byte-identical copy with Chroma and verified all **177** documents, metadata maps, parent links and stored original **384-dimensional** vector byte strings. The search index had 142 bitwise-identical vectors. The maximum difference after cosine normalization was `1.49e-8`, within the previously recorded `1e-7` tolerance. No document, metadata or index content change was found.
- Two independently opened copies returned identical ordered top-five hits, metadata and scores for six probes under both hybrid retrieval and the 12-candidate reranker. Table A.1.1 (page 47), the loan tree (page 33), the house formula (page 16) and the ROC figure (page 27) ranked first in their corresponding probes. Table 3.5.1 (page 18) ranked third in hybrid and second with reranking for the original Ridge question.
- The running FastAPI lifespan opened its own temporary copy and returned **$179,500** (page 16) and **0.09 AUC units** (page 27), reproducing Phase 10. The temporary copy absorbs Chroma's startup write. The audit confirmed identical canonical file hashes before and after the checks. Chroma vector searches ran on copies because its normal client open writes to SQLite. Application code and historical reports were left intact.
## Problems Encountered

- Hybrid-only Ridge retrieval selected surrounding text without Table 3.5.1. Replaying a draft that cited the absent source correctly returned HTTP 502.
- Opening the canonical Chroma directory directly during early verification changed the SQLite file at the byte level through Chroma's own maintenance. The other collection files retained their stored hashes. Logical content was checked against the active verified artifacts.
- Initial restricted live calls failed at provider access. Network-enabled tests exercised the provider successfully. One SDK attempt failed after reaching generation. One live Ridge answer cited prose without the table even though an earlier attempt cited both.

## Solutions Implemented

Enable the existing reranker in the default API profile and make hybrid-only operation configurable. Open a disposable copy of the persistent index to keep Chroma maintenance away from the canonical database. Retain source verification for both retrieval profiles. The live test requesting Table 3.5.1 now names the table explicitly. Replayed offline coverage retains the original assessment wording and verifies both citations.

## Known Limitations and Unresolved Issues

The original SQLite file's historical byte hash differs after early access. Its verified retrieval content and other index artifacts remain intact, and the final lifecycle left the protected files byte-identical across the verified run. No restoration or rebuild was performed. Hybrid-only mode may miss necessary sources. Gemini availability, wording and selection among verified sources can vary. Calculations remain limited to the two approved handlers. Submission readiness and Phase 12 testing remain outside this phase.

## Reproduction Commands

Run from `backend/` in PowerShell.

```powershell
./.venv/Scripts/python.exe -B -m uvicorn app.main:app
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ask -Method Post -ContentType 'application/json' -Body '{"question":"Which algorithms are slow to scale to big data?"}'
```

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
./.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider
$env:RUN_GEMINI_LIVE = '1'
./.venv/Scripts/python.exe -B -m pytest -q -s -p no:cacheprovider tests/test_ask_api.py tests/test_gemini_live.py -k live
Remove-Item Env:RUN_GEMINI_LIVE
```

## Dependencies on Previous and Next Phases

Uses the approved retrieval, evidence validation, Gemini and calculator phases. Phase 12 can continue full-system testing after Phase 11 approval.

## Current Approval Status

The user approved Phase 10 and authorized Phase 11. Phase 11 is implemented and awaiting approval. Phase 12 is pending.

