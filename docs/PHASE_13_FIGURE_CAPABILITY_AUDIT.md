# NidusLab figure understanding capability audit

Supplementary Phase 13 QA. No implementation fixes were applied.

## Scope and method

Inspected the original artwork for all 18 figures on 16 distinct PDF viewer pages. Compared the visual reading with the Phase 4 records, active transcription-v2 parents and persisted Chroma documents. The index was opened from a disposable copy. The ranking test uses one question and one designated figure parent per figure, with MRR over the full child ranking. Separately, 11 probes used live Gemini with verified parent text. Live source metadata and quotations were checked against the active records and PDF folios.

## Inventory and visual contents

**18 identified, 18 extracted as verified descriptions, 18 searchable beyond the caption, 0 caption-only.** Each figure had one searchable child. All 18 figure numbers, sections and viewer/printed page mappings matched. All descriptions, axes, legends and relationships in the annotations were present in the persisted searchable text. Caption wording matched the visually inspected PDF for 18/18. Direct normalized extraction matched 16/18. The two differences were line-broken hyphenated terms in Figures 2.2.1 and 6.1.1.

| Figure | Viewer / printed | Verified visual content | Precision or scope limit |
|---|---:|---|---|
| 1.5.1 | 8 / 4 | Workflow labels and tuning/new-data feedback arrows | Diagram has no quantitative axes |
| 2.2.1 | 12 / 8 | Gaussian means and spreads, correlation 0.7, tilted contours and ticks | Curve samples are not encoded |
| 2.3.1 | 13 / 9 | Smooth path at η = 0.1, zigzag at η = 0.6, star at origin, w₁/w₂ axes | Exact intermediate coordinates unavailable |
| 3.2.1 | 16 / 12 | Fit legend **1.91x + 3.43**, labelled axes and residuals | Exact raw scatter coordinates unavailable |
| 3.3.1 | 17 / 13 | Degrees 1, 3 and 12, dashed true pattern, oscillation | Exact fit/sample coordinates unavailable |
| 3.4.1 | 18 / 14 | Bias² falls, variance rises, expected test error is U-shaped | **Manual review**. Unnumbered complexity axis and overlapping sweet-spot label |
| 4.1.1 | 21 / 17 | Sigmoid at 0.5 for z = 0, black boundary and probability scale | No exact pointwise probability field |
| 5.2.1 | 25 / 21 | Validation fold rotates, five scores averaged | Individual numeric scores are absent |
| 5.3.1 | 27 / 23 | k-NN k = 15, AUC 0.95; logistic regression AUC 0.86; random-guess diagonal; FPR/TPR axes | No exact off-label ROC samples |
| 5.5.1 | 27 / 23 | Training loss falls while validation loss levels off or rises; marker before tick 80 | **Manual review**. Roughly 76 is visual only and the exact epoch is unprinted |
| 6.1.1 | 29 / 25 | k = 1, 15, 75 and jagged-to-oversmoothed boundaries | No printed axis values |
| 7.1.1 | 33 / 29 | Four loan-tree paths, 40k and 0.45 thresholds | Strict “above” tests must be preserved |
| 7.1.2 | 34 / 30 | At p = 0.5, entropy and twice Gini peak at 1, misclassification at 0.5 | Intermediate values are plot reads |
| 7.3.1 | 36 / 32 | Three circled support vectors, dashed margins and curved RBF boundary | No exact support-vector coordinates recorded |
| 8.1.1 | 39 / 35 | Layer sizes 3/4/4/2, all adjacent layers fully connected, caption says 46 parameters | Individual edge weights are absent |
| 8.2.1 | 39 / 35 | ReLU flat at zero for negative inputs, dashed Leaky ReLU slopes; positive branches coincide | **Manual review**. Negative slope is unlabelled |
| 9.1.1 | 43 / 39 | Black crosses are centroids, panels show 1/2/10 iterations | No printed centroid coordinates |
| 9.3.1 | 45 / 41 | Principal directions, individual bars, cumulative curve, about 20 of 64 at 90% | **Manual review**. Crossing approximate and exact bar heights unprinted |

Numerical accuracy is evaluated against displayed values and visually readable relationships, with no claim about unprinted raw samples. The six live supported probes containing numerical facts (CONTOUR, ROC, LOAN, PCA, COMPARE, AXES) were correct on the checked values or labels. PCA preserved “about.” Four exact-detail probes correctly refused. The quantity “46 parameters” in Figure 8.1.1 is faithfully transcribed from the caption, but a conventional fully connected 3→4→4→2 network with one bias per non-input node implies 12+16+8+4+4+2 = 46. No discrepancy was found.

## Retrieval, grounding and citations

| Strategy | Recall@1 | Recall@3 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| Hybrid | 16/18 | 18/18 | 18/18 | 0.944444 |
| Cross-encoder | 18/18 | 18/18 | 18/18 | 1.000000 |

Hybrid ranked Figures 3.2.1 and 9.3.1 second. These targeted probes are descriptive, not a held-out estimate of general accuracy.

Live Gemini returned **7/7 correct supported responses** on manual comparison with the artwork, and **4/4 unsupported exact-detail prompts refused** with zero citations. The comparison correctly contrasted polynomial underfit/overfit and k-NN boundaries and cited both pages, 17 and 29. All **8 emitted citations and 13 supporting quotes** passed independent validation. The early-stop epoch and Leaky ReLU slope were blocked locally. Sweet-spot coordinates and individual PCA bar values reached Gemini before abstention. The axes prompt sent five parents, four of them unnecessary for the final answer. No provider errors occurred in these probes.

A focused Playwright test replayed the verified live comparison response through the running Vite frontend and original PDF. Both reference cards selected and rendered their correct viewer pages (17 and 29). The test passed in 4.3 seconds. The recorded response was replayed in the browser, while live API grounding was tested separately.

## Limitations and recommended improvements

The application reasons over verified text descriptions of figures. It does not inspect PDF pixels at question time. Graph labels and chart readings are covered selectively. Structured descriptions may lack a unique literal text match in the viewer, so a correct citation may open a page without a highlight. A page containing two figures can also require scrolling.

1. Preserve the four manual-review flags. Tag displayed exact quantities, approximate visual readings and unprinted quantities separately, and test local refusal for all four categories.
2. Use explicit figure IDs and axis/legend intent to narrow context for single-figure questions. Measure irrelevant parent inclusion and both-figure coverage on a broader paraphrase set.
3. Evaluate approved figure bounding boxes for precise scrolling when a verified visual description has no literal PDF quote. Keep those boxes distinct from text highlights.
4. Add more independent probes per figure, including near-miss labels, comparisons and unit or qualifier errors, before generalizing from the scores above.

## Evidence and preservation

- [All-figure inventory and offline ranking](../backend/evaluation/phase13_figure_capability_offline.json)
- [Live questions, responses and citations](../backend/evaluation/phase13_figure_capability_live.json)
- [Original reference book](../backend/data/Machine_Learning_Essentials.pdf)

The audit compared protected hashes around each backend run. No canonical database, approved corpus, application code or prior evaluation report changed. No index or embedding artifact was regenerated. Phase 13 approval remains pending.