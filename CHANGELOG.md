# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-13

First release.

### Added

- Deterministic faithfulness and citation-accuracy scoring for any
  `(question, retrieved chunks, answer)` triple. The support rule checks content-token
  coverage, numeric fidelity and negation parity against the cited chunk, and reports
  the reason for every claim it rejects.
- A hand-labelled gold set: 35 questions over 16 documents and 275 sentences, with
  `gold-check` validating every sentence id and every required phrase against the
  corpus.
- Three chunking strategies (120-token sliding window, 5-sentence window, section
  aware with heading breadcrumbs) over a pure-Python BM25 retriever, compared end to
  end with percentile bootstrap confidence intervals.
- `score` for any pipeline's JSONL logs, including `--citation-mode all` for pipelines
  that do not emit inline citations.
- Optional LLM judge for any OpenAI-compatible endpoint (Groq free tier by default),
  cached by prompt hash, falling back to the deterministic scorer when no key exists.
- 14 hand-written scorer probes with expected verdicts, run by
  `python -m rag_eval probes`.
- CLI with five subcommands: `run`, `score`, `probes`, `gold-check`, `report`.
- 46 tests and 94% line coverage over the package, mypy clean, ruff clean, pre-commit
  hooks for lint, format, types and whitespace.
- Dockerfile that runs the suite at build time, `.env.example` for the judge keys, MIT
  license.

### Measured

- Section chunking matched the best answer quality on half the context of fixed
  windows: 156 tokens per question against 313 at k=3, key facts 0.890, recall 0.943.
- Citing the top chunk for every claim cost about 0.30 faithfulness in every
  configuration (0.63 to 0.73 against 0.94 to 1.00).
- Fixed windows lost about 5% of claims to their own sentence boundaries.

### Known limits

See the Limits section of the README. The generator is extractive rather than an LLM,
the gold set is small and single-labelled, and no LLM-judged numbers are reported.
