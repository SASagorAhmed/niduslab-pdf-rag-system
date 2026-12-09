# Textbook table verification

## Ridge question

The exact reported question retrieved Table 3.5.1 at hybrid rank 3 and reranked rank 2. It passed evidence sufficiency and the table was selected for generation. The original page 18 row “Sets weights exactly to zero” reads **No** for Ridge and **Yes** for Lasso. Page 17 prose qualifies Ridge behavior with “rarely”, so the table answer is attributed to the table.

The live companion reproduction returned HTTP 502 at intent selection. The reported earlier insufficient-evidence reply was not reproduced, so its precise cause remains unconfirmed. A distinct verified defect was that some named tables fell outside the candidate set and the generation request only carried flattened table text and excerpts. In the fixed local companion, the exact Ridge question returned the Ridge and Lasso distinction with the page 18 table citation.

## Inventory and visual verification

Rows exclude the column-heading row. The two page numbers are the PDF viewer page and the printed page. The active records match the independently transcribed 321 cell positions, including headings and intentionally blank corner cells. All 15 captions and page mappings were checked against the original PDF. Visual review used the original table crops and covered wrapped cells, units, formula notation, row alignment, multi-column layouts, and the confusion matrix axes.

| Table | Original caption | Section | PDF / printed | Rows × columns | Active extraction |
|---|---|---|---:|---:|---|
| 1.2.1 | A toy housing dataset. Each row is one example; the last column is the target. | 1.2 Data, Features and Targets | 6 / 2 | 5 × 6 | Match |
| 1.3.1 | The main learning paradigms at a glance. | 1.3 Types of Learning | 7 / 3 | 4 × 4 | Match |
| 2.3.1 | Optimisation methods compared. | 2.3 Optimisation | 13 / 9 | 5 × 4 | Match |
| 3.5.1 | Ordinary, ridge and lasso regression compared. | 3.5 Regularisation | 18 / 14 | 5 × 4 | Match |
| 4.4.1 | Generative versus discriminative classification. | 4.4 Generative and Discriminative Approaches | 22 / 18 | 6 × 3 | Match |
| 5.3.1 | The binary confusion matrix. | 5.3 Measuring Classification Performance | 25 / 21 | 2 × 3 | Match, including axes |
| 5.3.2 | Classification measures derived from the confusion matrix. | 5.3 Measuring Classification Performance | 26 / 22 | 5 × 3 | Match |
| 5.5.1 | Reading training and validation errors. | 5.5 Diagnosing Problems | 28 / 24 | 3 × 4 | Match |
| 6.1.1 | Common distance measures and where they are used. | 6.1 k-Nearest Neighbours | 30 / 26 | 4 × 3 | Match |
| 6.2.1 | k-nearest neighbours versus Naïve Bayes. | 6.2 Naïve Bayes | 31 / 27 | 6 × 3 | Match |
| 7.2.1 | Bagging versus boosting. | 7.2 Ensemble Methods | 35 / 31 | 5 × 3 | Match |
| 7.3.1 | Common kernels. | 7.3 Support Vector Machines | 36 / 32 | 3 × 3 | Match |
| 8.2.1 | Activation functions at a glance. | 8.2 Activation Functions | 40 / 36 | 5 × 3 | Match |
| 9.3.1 | Summary of the unsupervised methods in this chapter. | 9.3 Dimensionality Reduction | 46 / 42 | 5 × 4 | Match |
| A.1.1 | A practical guide to the algorithms in this book. | A.1 Algorithm Selection Guide | 47 / 43 | 8 × 5 | Match |

The legacy Table 1.2.1 extract flattened the superscript in `m²` to `m2`. Transcription-v2 already restores it. Table 5.3.1 stored both axis labels, but the browser omitted them before this fix. Table 5.5.1 has two rows labeled Low. The second cell probe needed an explicit data-row number to disambiguate them. [Independent cell transcription](backend/audits/phase5/visual_tables.txt)

## Retrieval

All 15 tables have one searchable child each in the copied ChromaDB index. The 105 probes cover seven query types per table. Baseline hybrid and reranked top-five inclusion were **88/105** and **97/105**. The baseline evidence plan passed the intended table to generation on **97/105**. Explicit-name anchoring raised that to **104/105** without changing the raw ranker measurements or global thresholds.

| Probe type | Baseline evidence plan | Named-table fix |
|---|---:|---:|
| Table number | 11/15 | 15/15 |
| Caption | 15/15 | 15/15 |
| Row | 13/15 | 15/15 |
| Column | 14/15 | 15/15 |
| Cell | 15/15 | 15/15 |
| Comparison | 15/15 | 15/15 |
| Semantic wording | 14/15 | 14/15 |

The remaining measured semantic miss was Table 5.3.2 on wording about true negatives and false positives. The structured-cell and explicit-caption checks supplement semantic ranking. An exact reference can select its complete current parent even outside the reranked top five. The existing unsupported-detail check still applies. [Baseline probe results](tmp/table-audit-before.json) · [Named-table probe results](tmp/table-audit-baseline.json)

## Answer and citation verification

| Run | Outcome |
|---|---|
| Live companion baseline | 8/37 supplied correct responses with the expected table and page. The other 29 returned HTTP 502, including 28 intent-provider errors and one answer-provider error. |
| Local companion, simulated intent-provider outage | 30/30 exact cell questions answered correctly with the expected table and page, two per table. The second repeated-label question used an explicit row number. |
| Ridge regressions in the local outage test | 6/7 answered and cited Table 3.5.1 on page 18, including the “fitted feature” paraphrase. |
| Live shrinkage regression | Answered with page 17 prose and preserved “rarely”. The live response cited the prose alone. |

The local cases exercised the real HTTP handler and approved corpus. The outage was simulated, and exact lookup responses were derived from current cells with literal header and row witnesses. A separate captured generation request for each of the 15 tables confirmed complete captions, headings, rows and axes. JSONL records include each question, expected cell, actual response and citation. The browser audit verified display and page navigation for all 15 tables, including exact headings and cells and the two restored axes. [Live answers](tmp/table-live-baseline.jsonl) · [Local answers](tmp/table-verified-local-final.jsonl) · [Browser output](frontend/test-results/table-inventory-final/)

## Changes and recommended follow-up

Final backend regression returned **155 passed, 11 opt-in skips**. The all-table Chromium test and production build passed.

- `backend/app/table_evidence.py` checks specific captions and unambiguous headings and row or cell anchors. It provides exact cell and comparison answers derived from the approved table.
- `backend/app/answer_generator.py` includes structured headings, axes and rows in table evidence and retains original excerpts for citation verification.
- `backend/ui_api.py` supports exact table lookup during an intent-provider failure. Ambiguous or general factual requests use the existing provider and verification path.
- `backend/app/book_visuals.py` and `frontend/src/BookVisual.tsx` expose and display the stored matrix axes. `backend/tests/test_book_visuals.py`, `backend/tests/test_chat_intent.py` and `frontend/tests/table-inventory.spec.ts` verify the regressions.

Evaluate the remaining semantic miss and whether the shrinkage reply should include the table alongside its qualified prose citation. Repeat the full live answer audit when provider capacity permits. The evidence points to leaving the approved index and global evidence thresholds in place.
