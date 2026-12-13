# Security

## Reporting

Report a vulnerability privately through GitHub's advisory flow:
<https://github.com/Soumyadeep143/rag-eval-harness/security/advisories/new>. Please do
not open a public issue for a security problem. Expect an answer within a few days.

## What this project touches

- No network access in the default path. The harness, the retriever, the scorer, the
  gold set and the probes are offline and read only local files.
- The optional LLM judge is the one component that makes a network call. It sends the
  claim and the cited chunk to the endpoint you configure. If your documents are
  sensitive, leave it off; the deterministic scorer never leaves the machine.
- API keys are read from environment variables (`GROQ_API_KEY`,
  `RAG_EVAL_JUDGE_API_KEY`) and are never written to disk by the harness. The judge
  cache stores verdicts, not credentials, and is git-ignored.
- The `score` command parses JSONL from disk. It does not execute anything from the
  input, but it will read a very large file happily, so point it at logs you trust.

## Supported versions

The latest release on `main` is the supported version. Fixes go there rather than to
older tags.
