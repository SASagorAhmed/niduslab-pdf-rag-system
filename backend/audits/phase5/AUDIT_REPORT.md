# Independent audit of Phase 5 chunking

**Overall status: FAIL for exact visual transcription.** The audit found five flattened superscripts across three complete records and their three searchable segments. Coverage, source metadata and downstream alignment passed. Four figures have individual details that remain unlabelled or approximate.

## Scope and method

- Re-read all 48 pages from the PDF. Compared the original positioned text blocks with Phase 3 extraction and the archived Phase 5 blocks. Matched section names against the original heading typography and checked the printed folios against the PDF.
- Re-rendered all 15 tables and 18 figures, and the four numbered equations, three prose relations and 10 worked examples. Compared every table cell against an independently transcribed matrix. For figures, compared captions against the source PDF and checked the visual descriptions against labelled axes, legends and diagram connections.
- Independently checked 162 parent IDs, 177 segment IDs, their metadata and contiguous text reconstruction. Confirmed each structured source payload equals its original extraction entry.
- Regenerated all embeddings on CPU and opened a temporary copy of ChromaDB for verification. Compared hashes of 172 existing input, extraction, vector and index files before and after. No existing project artifacts were changed.

## Results

| Area | PASS | FAIL | NEEDS MANUAL REVIEW |
|---|---:|---:|---:|
| Text records | 111 | 1 | 0 |
| Tables | 14 | 1 | 0 |
| Figures | 14 | 0 | 4 |
| Numbered formulas | 4 | 0 | 0 |
| Prose math relations | 3 | 0 | 0 |
| Worked examples | 9 | 1 | 0 |
| **Total** | **155** | **3** | **4** |

**PASS — Coverage and metadata.** All 771 original text blocks matched the archive. The 724 content blocks are accounted for by complete records and every parent text reconstructs exactly from its segment cores. The 47 excluded blocks contain only folios or folios with uppercase running heads such as chapter titles and section names. All 47 are itemized in the JSON, one each on PDF pages 2–48. The unnumbered cover contributed none. All 177 segments retain the correct deterministic ID, parent ID, 1-based viewer page, printed label, section, type and applicable figure or table label. The longest segment was 255 word-pieces including special tokens.

**PASS — Downstream alignment.** All 177 regenerated 384-dimensional vectors were bitwise identical to the saved matrix. Chroma contained 177 documents with exact segment text, metadata, valid parent links and original vector bytes. Chroma's indexed cosine vectors differed from the original matrix by at most 1.4901161193847656e-08 per component. No nonfinite values were found.

## Exact failures and proposed corrections

| PDF / printed page | Record and exact location | Observed | Proposed |
|---|---|---|---|
| 6 / 2 | Table 1.2.1, second header cell | Area (m2) | Area (m²) |
| 16 / 12 | Reading a fitted model, worked-example body | 100 m2 | 100 m² |
| 19 / 15 | §3.6, Coefficient of determination | R2 | R² |
| 19 / 15 | Exercise 3.1 | 70 m2 | 70 m² |
| 19 / 15 | Exercise 3.2 | R2 | R² |

Affected record and segment pairs:

- PDF 6: record-3779668f151ba8d2fdf5c9c44d3eaa5cd28af18ac7109cc72c8366a1c2e45b58 → segment-5c96c74d579bfcbbf625474b96b673c3853849a0745f25cf5ac498762960f0af
- PDF 16: record-5fa66cf0cea070c03de22581e8294894ca17466787084fa69e56856fd3e4cfff → segment-1498f9a585fc6027bb506ebe2f114c34cc73c2042debe4d7975e7cf17ff782e1
- PDF 19: record-57e08175ede4a64c99299422222780e1e632126012cbafb0f79a3228199b8e59 → segment-511e19f64d1eec02bb0080f20b2b3be93f2712b709b5171850f43a81d504fb96

The original PDF typography and Phase 3 positioned spans still contain the superscript evidence. The raw text output flattened it, and Phase 5 copied the flattened text. The house model's separately normalized formula and units already say m². Its coefficients, printed substitution, prediction and residual are correct.

With approval, preserve the raw extract and restore these superscripts in the normalized table and searchable text using source span evidence. Rebuild and re-audit derived records and their embeddings before reindexing. Because IDs incorporate text, the affected IDs will change. Use a staged index rebuild so old IDs do not remain present.

## Tables

All 321 header and data cells were compared, with the sole mismatch above. Blank stub headers were preserved. Confusion-matrix row orientation and column orientation were independently checked as Actual and Predicted.

| Table | PDF page | Status |
|---|---:|---|
| 1.2.1 | 6 | FAIL, area header typography |
| 1.3.1 | 7 | PASS |
| 2.3.1 | 13 | PASS |
| 3.5.1 | 18 | PASS |
| 4.4.1 | 22 | PASS |
| 5.3.1 | 25 | PASS |
| 5.3.2 | 26 | PASS |
| 5.5.1 | 28 | PASS |
| 6.1.1 | 30 | PASS |
| 6.2.1 | 31 | PASS |
| 7.2.1 | 35 | PASS |
| 7.3.1 | 36 | PASS |
| 8.2.1 | 40 | PASS |
| 9.3.1 | 46 | PASS |
| A.1.1 | 47 | PASS |

## Figures

All 18 captions matched the PDF once whitespace and discretionary line-break hyphens were normalized. Each searchable segment contains its description and its checked labels, axes or relationships. The four uncertainty notes remain attached to the complete figure records.

| Figure | PDF page | Status and reviewed evidence |
|---|---:|---|
| 1.5.1 | 8 | PASS — workflow order, tuning feedback and dashed new-data arrow |
| 2.2.1 | 12 | PASS — Gaussian means, spreads, axes and ρ = 0.7 |
| 2.3.1 | 13 | PASS — η = 0.1 and 0.6, w₁/w₂, minimum and zigzag path |
| 3.2.1 | 16 | PASS — axes, 30 observations, fit ŷ = 1.91x + 3.43 and residuals |
| 3.3.1 | 17 | PASS — degrees 1, 3, 12, axes and dashed underlying curve |
| 3.4.1 | 18 | NEEDS MANUAL REVIEW — legend and curves match. Sweet-spot annotation overlaps the legend and its x coordinate is unlabelled. |
| 4.1.1 | 21 | PASS — sigmoid exponent, axes, color scale and probability-0.5 boundary |
| 5.2.1 | 25 | PASS — five rounds, one moving held-out fold and mean score |
| 5.3.1 | 27 | PASS — ROC axes, k = 15, AUCs 0.95 and 0.86, random-guess diagonal |
| 5.5.1 | 27 | NEEDS MANUAL REVIEW — curves and axes match. No exact early-stop epoch is printed. |
| 6.1.1 | 29 | PASS — k = 1, 15 and 75, decision regions and unlabelled axes |
| 7.1.1 | 33 | PASS — all four loan-tree paths, both thresholds and terminal decisions |
| 7.1.2 | 34 | PASS — entropy, Gini ×2, misclassification, axes and peaks |
| 7.3.1 | 36 | PASS — separator, margin, three circled vectors, axes and RBF boundary |
| 8.1.1 | 39 | PASS — full adjacent-layer connectivity, 3→4→4→2 and 46 parameters |
| 8.2.1 | 39 | NEEDS MANUAL REVIEW — axes and curves match. Exact negative Leaky ReLU slope is unlabelled. |
| 9.1.1 | 43 | PASS — 1, 2 and 10 iterations, three clusters and centroid crosses |
| 9.3.1 | 45 | NEEDS MANUAL REVIEW — PC arrows, axes and legend match. The 90% crossing is approximate and individual bar values are unlabelled. |

## Math and worked examples

All seven expression records are whole in their linked segments. Bayes retains the numerator, denominator and conditional direction. Gradient descent retains the subtraction and rate-times-gradient product. The linear model retains the additive intercept and multiplicative weight. Sigmoid retains the negative exponent and complete denominator. The three prose relations correctly translate the source explanations for the dot product (indexed terms), RMSE and MAE (square root and absolute residuals), and odds and log-odds (complement and natural logarithm).

| Worked example | PDF page | Status and reviewed values |
|---|---:|---|
| A medical test | 11 | PASS — 1% prevalence, 95% sensitivity, 5% false positive rate, 95 of 590 ≈ 16% |
| Reading a fitted model | 16 | FAIL — only the unit typography in prose. 40 + 210 − 30 = 220 thousand dollars and 235 − 220 = +15 are preserved. |
| Interpreting a credit model | 21 | PASS — 0.4 increases odds by about 1.5×; −0.7 roughly halves them |
| From scores to probabilities | 22 | PASS — 2.0, 1.0 and 0.1 give about 66%, 24% and 10%; cat wins |
| Why accuracy can mislead | 26 | PASS — inputs yield 99.4% accuracy, about 67% precision, 80% recall and about 73% F1; the baseline has 99.0% accuracy and 0% recall |
| Classifying a new customer | 30 | PASS — four of five neighbours repaid, 80% vote fraction |
| Filtering a message | 31 | PASS — 40% spam prior, the two word clues, and roughly 4:1 odds / 80% posterior. The book does not state exact likelihoods. |
| One training step in words | 40 | PASS — $250,000 prediction, $230,000 actual, $20,000 difference, and direction of the update |
| Segmenting customers | 44 | PASS — scaled spend and frequency, three groups, each centroid's role |
| Compressing images | 45 | PASS — 64 inputs, about 20 components, 90% explained variation and roughly two-thirds reduction |

## Reproduce

From backend, choose new output filenames. The scripts open reports in create-only mode and import no project chunking, embedding or indexing code.

```powershell
.\.venv\Scripts\python.exe -B audits/phase5/audit_content.py content-audit-rerun.json
.\.venv\Scripts\python.exe -B audits/phase5/audit_alignment.py alignment-audit-rerun.json
```

The existing content and alignment JSON files contain record-level and numerical evidence. Original PDF renders used for manual review are under review/.
