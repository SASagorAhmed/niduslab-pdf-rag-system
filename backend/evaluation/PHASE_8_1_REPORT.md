# Phase 8.1 — Retrieval improvement and evidence sufficiency

## Outcome

The 12-candidate cross-encoder brought the original overfitting question from
rank 80 to rank 1. On the expanded dataset it found all 42 designated parents
in the top three. It is available as an opt-in experiment. The existing
Phase 8 retrieval default and its saved results are unchanged.

Evaluation used the original 38 questions and 24 added questions (12
paraphrases and 12 unsupported). The combined set has 42 in-book questions and
20 out-of-book questions. Ranking scores measure the first child that resolves
to each designated parent. MRR uses all 177 segments. Evidence policy
thresholds were fitted on only the original 38 cases by minimizing false
acceptance rate plus false rejection rate. Ties favored passing more
designated parent records. The extension was used for a separate threshold
check. The questions and guard families were developed in the same phase, so
this is a diagnostic extension rather than a blinded generalization test.

## Ranking

| Method | Recall@1 | Recall@3 | Recall@5 | MRR | Overfitting rank | CPU median | CPU p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phase 8 hybrid | 78.6% | 85.7% | 90.5% | .8323 | 80 | 23.24 ms | 27.98 ms |
| Expanded hybrid | 78.6% | 88.1% | 95.2% | .8425 | 44 | 23.24 ms | 47.76 ms |
| Hybrid over 100 candidates | 78.6% | 85.7% | 90.5% | .8329 | 46 | 26.06 ms | 31.33 ms |
| BM25 order | 81.0% | 92.9% | 97.6% | .8810 | 1 | 23.24 ms | 28.10 ms |
| Dense/BM25 reciprocal-rank fusion | 73.8% | 90.5% | 92.9% | .8288 | 5 | 23.39 ms | 28.25 ms |
| Expanded reciprocal-rank fusion | 73.8% | 92.9% | 95.2% | .8288 | 6 | 23.39 ms | 47.93 ms |
| Cross-encoder over first 12 fused candidates | 83.3% | 100% | 100% | .9127 | 1 | 473.68 ms | 630.31 ms |
| Cross-encoder over first 24 fused candidates | 83.3% | 100% | 100% | .9127 | 1 | 936.39 ms | 1254.19 ms |

Timings are warmed single-question CPU measurements on this machine. Full
candidate lists are collected for exact MRR, including for BM25, whose ties
inherit semantic order. Query expansion timings include encoding the original
question to preserve its raw cosine scores for evidence diagnostics. The
cross-encoder compares the original question and each candidate directly. Its
published relevance scores are logits, not probabilities.

Query expansion adds an overfitting glossary cue when the wording describes
memorization or quirks of training samples. Expanding the dense query alone
did not solve the original miss. Increasing the reranking pool exposed the
correct chunk but its dense score still kept it far below the leaders. Rare
lexical cues such as “accidental quirks” helped BM25. Rank fusion improved
candidate coverage, and the cross-encoder recovered the definition for the
original question and its three new paraphrases at ranks 1, 1, 2, and 3.
The rank-12 and rank-24 runs had the same aggregate ranking accuracy. The
12-candidate run also ranked the four mandatory sources 1, 2, 1, and 1.

No gold source fell outside the cross-encoder top five. The seven rank-one
misses were TB02 (ridge prose outranked the designated table), TB06 and TB07
(prose or worked example outranked the requested table), P02 and P03
(generalisation prose outranked the definition), P05 (nearby chapter text
outranked the add-one definition), and P07 (regularisation prose outranked the
comparison table). The per-query JSON records all observed hits.

## Evidence sufficiency

An accepted question has at least one parent or coherent parent group that
passes the evaluated screen. “Gold passes” counts cases in which the designated
parent itself is part of that qualifying evidence. These are screening results,
not answer validation.

| Ranking and evidence screen | Unsupported rejected | False acceptance | False rejection | Gold passes |
|---|---:|---:|---:|---:|
| Phase 8 hybrid, calibrated cosine | 11/20 (55%) | 9/20 (45%) | 2/42 (4.8%) | 34/42 |
| Phase 8 hybrid, cosine plus field checks | 20/20 (100%) | 0/20 (0%) | 2/42 (4.8%) | 34/42 |
| Cross-encoder 12, weighted coverage only | 19/20 (95%) | 1/20 (5%) | 15/42 (35.7%) | 26/42 |
| Cross-encoder 12, cosine and single-parent coverage | 17/20 (85%) | 3/20 (15%) | 13/42 (31.0%) | 28/42 |
| Cross-encoder 12, allow same-section evidence unions | 17/20 (85%) | 3/20 (15%) | 13/42 (31.0%) | 29/42 |
| Cross-encoder 12, require multiple same-section parents | 18/20 (90%) | 2/20 (10%) | 22/42 (52.4%) | 19/42 |
| Cross-encoder 12, cosine plus field checks | 20/20 (100%) | 0/20 (0%) | 2/42 (4.8%) | 35/42 |
| Cross-encoder 12, relevance plus field checks | 20/20 (100%) | 0/20 (0%) | 3/42 (7.1%) | 39/42 |

The original 0.60 and 0.65 experiments illustrate the trade-off on the eight
Phase 8 negatives. In the expanded analysis the original-only calibration
selected 0.598118 for baseline cosine, 0.644994 for cosine on the cross-encoder
top five, and −2.330467 for the cross-encoder relevance logit. These are
operating points estimated from this dataset. None was installed as a global
answerability rule. At the cross-encoder relevance operating point, all eight
original unsupported questions and all 12 added unsupported questions were
rejected after field checks. The extension still produced three false
rejections: P01 (overfitting paraphrase), P04 (parameters versus
hyperparameters), and P11 (gradient step). They all had the gold parent in
the top three, but the learned relevance threshold rejected the evidence.

For the original overfitting question, the correct parent had distance 0.836663
and cross-encoder score 1.640085. Cosine accepted a nearby generalisation
passage and screened out the actual definition. The relevance-plus-field
policy admitted the definition. The bank example and the scatter plot had
related text but no individual salaries or full exact coordinate list. Field
checks rejected both. Exact early-stop epoch and activation slope requests
were also rejected because the source marks those values as unverified.
The field rules cover known request families; new unsupported facts can still
pass. The small extension cannot establish a reliable zero false-acceptance
rate on unseen questions.

## Reproduction and verification

From backend:

```powershell
.\.venv\Scripts\python.exe -B -m app.cross_encoder --download-model
.\.venv\Scripts\python.exe -B -m app.retrieval_experiment
.\.venv\Scripts\python.exe -B -m app.evidence_evaluation
.\.venv\Scripts\python.exe -B -m pytest -q
```

The cross-encoder model is pinned and checked before inference. Only model
files are downloaded. Queries and passages are processed locally. Chroma was
opened from a temporary copy during evaluation; all active source, embedding,
and index files matched their pre-run hashes. The original 38-query dataset and
Phase 8 report were preserved. **27 tests passed.**
