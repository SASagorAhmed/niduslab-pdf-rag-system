# AI usage

## Tools and roles

OpenAI Codex helped inspect the assessment, plan the architecture, implement
backend modules, write tests, run benchmarks, audit PDF evidence, and draft
the documentation. Sentence Transformers and the optional cross-encoder
are local runtime or evaluation models. Gemini generation has not been
implemented as an approved phase.

Codex drafted most of the code and test changes in the recorded development
sessions. The applicant supplied the documents and project constraints,
reviewed and approved phase boundaries, requested the monorepo and
independent audits, and approved the five exact transcription corrections.
Any edits made independently by the applicant should be added to this log
before submission. This log does not attribute unverified changes to them.

## Decisions and mistakes

- An early design considered starting with one global cosine cutoff.
  Evaluation showed that unsupported exact requests could be close to
  relevant passages. The Phase 8 retriever therefore leaves its cutoff off by
  default and keeps answer sufficiency separate.
- The initial extraction flattened superscripts in the housing table header,
  the fitted-model example and two types of notation on PDF page 19. A visual
  audit compared rendered typography to searchable text and caught five
  occurrences. The user approved a versioned fix. Original data was retained.
- A wider cross-encoder reranking pool was tested. At 24 candidates it had the
  same measured ranking accuracy as 12 candidates with higher CPU latency.
  The 12-candidate version is retained as an optional strategy.

## Ongoing record

For each approved implementation phase, record meaningful AI assistance,
human edits and decisions, and any mistakes found through verification.
The applicant should review this document for factual completeness before
sharing it with the assessment team.
