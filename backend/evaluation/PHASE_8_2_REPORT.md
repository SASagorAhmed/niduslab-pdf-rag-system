# Phase 8.2 — Evidence sufficiency audit

## Scope and method

The audit reran the 12-candidate local cross-encoder over the active
transcription-v2 corpus, including all 42 answerable questions (the 12
paraphrases are part of that count), all 20 prior unsupported questions,
12 new hard negatives, and four follow-up negatives. Total: 78 questions.
Both evidence policies saw the same retrieved parents. Retrieval used a
temporary copy of the active Chroma database, and the input hashes matched
before and after. The earlier evaluation reports were also hash-checked.

The Phase 8.1 control uses its existing −2.330467 cross-encoder logit cutoff
and its explicit missing-field checks. Phase 8.2 leaves this cutoff fixed for
the existing fallback and adds explicit parent checks for definitions with
a consequence, contrasting definitions within one parent, and equations
with the requested operator. A passing parent supplies a traceable text
span. No quorum of sources is required. Additional exact fields must have
support in the same candidate record. Related concepts, unlabeled chart
points, or another experiment's numbers do not fill in missing evidence.

## Why the three questions failed

All three designated sources ranked first. Their cross-encoder logits
fell below the earlier cutoff, so the control rejected their evidence even
though it had found the right parent. The cutoff measured relative
relevance and did not establish whether the passage answered the question.

| Case | Question | Observed logit | Direct source evidence |
|---|---|---:|---|
| P01 | Why can a model ace the examples it saw but perform worse on unfamiliar ones after fitting the sample’s noise? | −3.797688 | PDF p. 16, printed p. 12, Definition 3.3.1. The definition ties learned noise and quirks to strong training performance and worse performance on new data. |
| P04 | What distinguishes knobs set by the practitioner from values fitted by the learner? | −3.436369 | PDF p. 8, printed p. 4, §1.6. The adjacent definitions in one record say that parameters are learned from training data and hyperparameters are chosen by the practitioner before training. |
| P11 | What term must be deducted from the current parameters in the equation for one gradient step? | −3.194842 | PDF p. 13, printed p. 9, Eq. 2.3.1. The signed expression is old weights minus learning rate times gradient. |

Each designated parent passed by itself. Unit tests also check fresh
wording and fixtures, verify that an unrelated discussion does not provide
the required relationship, and ensure that answering one part of a compound
question does not excuse an unsupported exact value.

## Retrieval accuracy

Retrieval was fixed for both evidence comparisons. On the 42 answerable
questions, Recall@1 was **83.3%**, Recall@3 was **100%**, Recall@5 was
**100%**, and MRR was **0.912698**. The cross-encoder remains opt-in.

## Evidence sufficiency accuracy

| Scope | False rejections, Phase 8.1 → 8.2 | False acceptances, Phase 8.1 → 8.2 |
|---|---:|---:|
| Original 62 (42 answerable, 20 unsupported) | 3/42 → 0/42 | 0/20 → 0/20 |
| First added challenge (12 unsupported) | — | 10/12 → 0/12 |
| Follow-up challenge (4 unsupported) | — | 3/4 → 1/4 |
| Combined | 3/42 (7.1%) → 0/42 (0%) | 13/36 (36.1%) → 1/36 (2.8%) |

All 42 designated answerable parents passed the updated evidence screen, up
from 39 under the control. Unsupported exact salaries and coordinate lists
continued to be rejected. The new checks also rejected requests for an
unreported AUC confidence interval and a precise loss at the early-stop
marker.

The first implementation falsely accepted H01 by borrowing the fraud
example's accuracy to support a request for specific training and test
accuracy values from the overfitting definition. The revision requires a
number for each explicitly named split in the same candidate record. It
rejected H01 and the split-accuracy questions in the follow-up set.

**Remaining false acceptance:** J02 asks for the exact initial means and
covariance matrices of a particular Gaussian mixture. The book discusses
the model and what its parameters mean, but does not give those
initialization values. The previous relevance fallback still passed the
related records. The direct checks and explicit field guards cover selected
request types. The fallback can still mistake topical proximity for support
on other request types. These diagnostics do not establish general reliability.

## Reproduction

From backend, with the pinned models already present:

```powershell
.\.venv\Scripts\python.exe -B -m app.evidence_audit_8_2
.\.venv\Scripts\python.exe -B -m pytest -q
```

The two challenge files and the per-question evidence_report_8_2.json
record the cases, retrieved child/parent references, direct proof passages,
guard reasons and both sets of decisions. No external inference service or
frontend is involved.
