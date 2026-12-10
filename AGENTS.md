# Repository phase workflow

These rules apply to the NidusLab project and all its development phases.

1. Before starting a phase, read [PROJECT_STATUS.md](PROJECT_STATUS.md) and the
   relevant prior phase documents in [docs/](docs/). Confirm the last approved
   milestone and respect any approval boundary.
2. After every phase, update its root `docs/PHASE_*.md` file,
   `PROJECT_STATUS.md`, and `CHANGELOG.md`. Include the actual changes, test
   commands and results, problems, fixes, and unresolved limitations. Keep the
   16 phase-document sections. Mark planned work as pending.
3. Record completion and approval separately. Only record approval after
   explicit user confirmation. Keep earlier evidence and historical reports.
4. Keep phase documentation at the repository root under `docs/`. Link
   generated evidence where it already lives. Do not put secrets in source,
   docs, reports or commands.
5. Keep benchmark claims tied to a verified run and corpus version. Use
   scratch paths or preserve existing reports when reproducing commands that
   regenerate data or evidence.


## Assessment and API contract

- Follow the original [NidusLab assessment](NidusLab_AI_Software_Engineer_Intern_Task.pdf) for technical requirements. Use only `Machine_Learning_Essentials.pdf` as answer evidence. Extract and cover text, structured tables, searchable figures, and formulas with their worked examples. Explain figure processing and its limitations in the README.
- Use the same pinned local MiniLM configuration for document and query embeddings, with the persistent ChromaDB cosine index. Use Gemini for grounded answer generation and Python for arithmetic.
- In the approved API phase, implement FastAPI `POST /ask` with request `{"question": "text"}` and response `{"answer": "text", "sources": [{"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1"}]}`. Use the 1-based PDF viewer page (1–48). Allowed types are `text`, `table`, `figure`, and `formula`. Use the table or figure label where applicable and an empty string otherwise. Validate empty or invalid input and handle unreadable files and provider failures explicitly.
- For unsupported questions return `I don't know. This information is not available in the provided book.` with empty sources. Use book evidence to correct false premises when possible.

## Source integrity, grounding, and calculations

- Preserve the original PDFs, approved datasets, historical evaluations, complete records, stable source IDs, and child-to-parent links. Preserve table rows, columns and headers, figure numbers and captions, and complete formulas and worked examples. Keep viewer pages and printed labels separate. Require a documented technical reason and explicit approval before regenerating approved embeddings or rebuilding the index.
- Give Gemini only relevant retrieved book evidence. Validate source IDs and supporting quotations in Python. Reject unsupported facts and invented formulas, numbers, or citations. Preserve units, precision, and approximation qualifiers. Read credentials from `backend/.env` or the process environment. Keep `.env` out of version control and maintain a placeholder-only `backend/.env.example`.
- Link calculations to a verified book formula or numerical relationship. Use predefined Python functions with validated values and units. Ask for missing inputs when applicable. Never run model-generated code or use `eval()`. Show the formula, substitutions, working and Python result, and cite the verified source.
- Require verified citations for supported answers and allow multiple sources. Keep book title, section number and title, viewer page, printed label when available, content type, figure or table label when applicable, and supporting evidence available internally. Project only the four assessment source fields into `/ask`.

## Change control, testing, and delivery

- Inspect the implementation, identify the files to change, and explain the proposed changes. Preserve unrelated behavior, avoid unnecessary dependencies and refactoring, reuse existing logic, and handle errors explicitly. Obtain explicit approval before deleting or overwriting verified project data.
- Follow inspect → plan → implement → test → verify → document → report → wait for approval. Run relevant unit and regression tests, including error cases, unsupported requests, and citation checks. Report mocked, local integration, and live API results separately. Tie claims to actual runs.
- Keep at least 20 assessment questions with expected answers, at least four each for text, tables, figures, calculations, and out-of-book requests. Record measured results and at least three genuine mistakes with causes in the test report. Maintain the README, architecture notes, and honest AI usage disclosure. The assessment calls for a 3–5 minute working demo showing a table, a figure and a calculation.
- On every backend code update prepared for deployment, increment `DEPLOY_BUILD` in `backend/app/main.py` (`1 → 2 → 3 → ...`) so `GET /` immediately confirms that the latest deployed revision is live on cPanel.

## Status and approval boundary

[PROJECT_STATUS.md](PROJECT_STATUS.md) is authoritative for current milestones and recorded approvals. Verify it before starting any phase. Older status statements in other project documents are historical. A phase requires explicit user approval regardless of its completion status.

## Additional Strict Engineering Rules

### 1. No Unnecessary Refactoring

Rewrite working code only for a genuine technical reason. Document that reason before changing the component.

Before modifying an existing component:
- Understand its current implementation.
- Check its dependencies.
- Identify possible side effects.
- Preserve existing working functionality.

### 2. Backup and Recovery

Before any approved destructive operation:
- Create a recoverable backup.
- Record file hashes where appropriate.
- Verify the backup.
- Preserve the previous working version and its verified backup until the replacement passes verification and receives approval.
- Require explicit approval before deleting verified historical data.

### 3. No Silent Failure

Never silently:
- Skip a PDF page.
- Drop a table row or column.
- Ignore a failed retrieval.
- Replace missing evidence with generated content.
- Suppress an API error.
- Return a fabricated citation.

Report failures explicitly.

### 4. Performance and Resource Management

Monitor:
- Embedding latency.
- Retrieval latency.
- Cross-encoder latency.
- Gemini API latency.
- Memory usage.
- ChromaDB storage.

Measure these during relevant verification and record the workload and environment. Avoid unnecessary model loading, duplicate initialization, and inefficient processing.

### 5. Final Submission Readiness

Before declaring the project submission-ready, independently verify:

- A fresh environment setup.
- Installation from requirements.txt.
- Backend startup.
- All required API endpoints.
- Complete assessment question coverage.
- Citation accuracy.
- Calculation accuracy.
- Unsupported-question handling.
- GitHub repository safety, including the contents and history for secrets and material without sharing permission. Apply the safety check before any public release. The assessment PDF requests private sharing with reviewers and the recruitment email requests a public link. Confirm the required visibility before submission or changing access.
- Working 3–5 minute demonstration.

Record evidence for each check. Do not claim submission readiness until these checks pass.
