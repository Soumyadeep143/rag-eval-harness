# rag-eval-harness

[![tests](https://img.shields.io/badge/tests-46%20passing-brightgreen)](tests)
[![coverage](https://img.shields.io/badge/coverage-94%25-brightgreen)](tests)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![stdlib only](https://img.shields.io/badge/dependencies-stdlib%20only-brightgreen)](requirements.txt)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A dependency-free harness that scores RAG answers for faithfulness and citation
accuracy, then uses those scores to compare chunking strategies on the same corpus.

**v1.0.0** · [CHANGELOG](CHANGELOG.md) · [contributing](CONTRIBUTING.md) · [security](SECURITY.md)

## The problem

A RAG demo usually stops at "it answered". The question that matters is whether the
answer is grounded, and whether the citation points at the passage that actually
supports it. Both fail quietly: a plausible sentence with a wrong `[2]` looks
exactly like a correct one until somebody checks by hand. This harness makes that
check cheap, repeatable and inspectable, and then uses it to answer a practical
question: does the chunking strategy change answer quality, or only the size of the
prompt?

## How scoring works

```mermaid
flowchart LR
    Q["Question"] --> IDX
    D["Corpus<br/>16 documents<br/>275 sentences"] --> CH["Chunker<br/>fixed / sentence / section"]
    CH --> C["Chunks"]
    C --> IDX["BM25 index"]
    IDX --> K["Top-k chunks"]
    K --> G["Extractive generator<br/>quotes sentences, adds [n]"]
    G --> A["Answer with inline citations"]
    K --> S["Scorer"]
    A --> S
    S --> M["Faithfulness<br/>Citation accuracy<br/>Citation coverage"]
    K --> R["Retrieval metrics"]
    GOLD["Hand-labelled gold set<br/>35 questions"] --> R
    M --> OUT["results.json<br/>results.md<br/>per-question traces"]
    R --> OUT
```

The unit of scoring is a **claim**: one sentence of the answer plus the citation
markers attached to it.

**Support rule.** A chunk supports a claim when all three checks pass:

1. **Lexical coverage.** At least 70% of the claim's content tokens (stop words
   removed, number words folded to digits, light suffix stemming) appear in the
   chunk. Catches claims the chunk does not talk about.
2. **Numeric fidelity.** Every number in the claim appears in the chunk. A single
   wrong digit fails the claim. This is the check that matters most in a manual:
   `54.6 V` and `58.4 V` are one keystroke apart and very different advice.
3. **Negation parity.** The claim and its best matching chunk sentence agree on
   whether a negation is present. Catches a dropped "not" and an invented one.

| Metric | Definition |
|---|---|
| Faithfulness | supported claims / claims. A claim with several citations counts as supported if at least one of them supports it. A claim with no citation cannot be supported. |
| Citation accuracy | supported citations / citations. Reported as n/a when a record carries no citations. |
| Citation coverage | claims carrying at least one citation / claims. |
| Recall@k | share of the hand-labelled gold sentences that appear in at least one retrieved chunk. |
| All gold found | share of questions where recall@k is 1.0. |
| MRR | 1 / rank of the first retrieved chunk containing a gold sentence. |
| Key facts | share of the question's required phrases present in the answer (stemmed token match). |
| Ctx tokens/q | whitespace tokens handed to the generator per question. The cost side of the trade. |

Intervals are percentile bootstraps over questions (1000 resamples, seed 13). A
deterministic rule is used rather than a model judge because it is inspectable,
free and stable across runs; `probes` measures what that costs in recall, and the
optional LLM judge exists for when lexical matching is not enough.

## Results

16 documents, 275 sentences, 35 questions. `k` is how many chunks are retrieved.

| Chunking | Citations | k | Recall@k | All gold found | MRR | Key facts | Faithfulness | Citation acc. | Citations given | Ctx tokens/q |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed | top1 | 2 | 0.900 | 0.886 | 0.900 | 0.814 | 0.662 | 0.662 | 1.000 | 221 |
| fixed | source | 2 | 0.900 | 0.886 | 0.900 | 0.814 | 0.943 | 0.943 | 1.000 | 221 |
| sentence | top1 | 2 | 0.919 | 0.886 | 0.914 | 0.862 | 0.733 | 0.733 | 1.000 | 123 |
| sentence | source | 2 | 0.919 | 0.886 | 0.914 | 0.862 | 1.000 | 1.000 | 1.000 | 123 |
| section | top1 | 2 | 0.905 | 0.886 | 0.886 | 0.890 | 0.705 | 0.705 | 1.000 | 105 |
| section | source | 2 | 0.905 | 0.886 | 0.886 | 0.890 | 1.000 | 1.000 | 1.000 | 105 |
| fixed | top1 | 3 | 0.929 | 0.914 | 0.909 | 0.809 | 0.633 | 0.633 | 1.000 | 313 |
| fixed | source | 3 | 0.929 | 0.914 | 0.909 | 0.809 | 0.948 | 0.948 | 1.000 | 313 |
| sentence | top1 | 3 | 0.919 | 0.886 | 0.914 | 0.852 | 0.676 | 0.676 | 1.000 | 183 |
| sentence | source | 3 | 0.919 | 0.886 | 0.914 | 0.852 | 1.000 | 1.000 | 1.000 | 183 |
| section | top1 | 3 | 0.943 | 0.943 | 0.895 | 0.890 | 0.657 | 0.657 | 1.000 | 156 |
| section | source | 3 | 0.943 | 0.943 | 0.895 | 0.890 | 1.000 | 1.000 | 1.000 | 156 |

Section chunking gives the best answers per token: at k=3 it leads on recall (0.943)
and key facts (0.890) while handing the generator 156 tokens per question against 313
for fixed windows. Fixed windows lose about 5% of claims to their own sentence cuts
(faithfulness 0.943 and 0.948 under correct attribution where the other two
strategies reach 1.000). And citing the top chunk for everything costs more than any
chunking choice here: faithfulness drops to 0.63 to 0.73 in every configuration.
`REPORT.md` has the long version, `results/results.md` has the intervals.

## Quickstart

Python 3.10 or newer. No dependencies, no keys, no network.

```bash
git clone https://github.com/Soumyadeep143/rag-eval-harness.git
cd rag-eval-harness

python3 -m rag_eval              # full comparison, default k = 2 and 3
python3 -m rag_eval run --k 2,4  # pick your own retrieval budget
python3 -m rag_eval gold-check   # validate the gold set against the corpus
python3 -m rag_eval probes       # check the scorer against hand-labelled probes
python3 -m rag_eval report       # re-render results.md from results.json
python3 -m unittest discover -s tests -q
```

`run` writes `results/results.json`, `results/results.md` and one
`results/answers_<strategy>_<policy>_k<N>.jsonl` per configuration, so every number
in the table traces back to the answer that produced it. The whole comparison takes
about 1.5 seconds.

`requirements.txt` is comments only, and that is the point: the harness, the
retriever, the scorer, the tests and the report all run on the standard library. CI
installs nothing but ruff.

## How this scored a real pipeline

The point of the harness is that it scores logs you already have. One record is one
question, the chunks the retriever returned, and the answer the model produced, with
inline `[n]` markers where `[1]` is the first chunk:

```json
{"id": "ext-01", "question": "...", "chunks": [{"chunk_id": "c1", "text": "..."}], "answer": "Sentence. [1] Another sentence. [2]"}
```

```bash
python3 -m rag_eval score --input your_logs.jsonl --out results/scored.jsonl
```

The repo ships `examples/external_answers.jsonl` with four records a real pipeline
could produce: a correct answer, a hallucinated number, a correct claim attached to
the wrong chunk, and an answer with no citation at all. This is the actual output:

```text
$ python3 -m rag_eval score --input examples/external_answers.jsonl

scored 4 records
  mean faithfulness       0.250  (n=4)
  mean citation_accuracy  0.333  (n=3)
  mean citation_coverage  0.750  (n=4)
  per-record scores: results/scored.jsonl
```

Four records, three numbers, and each one names a different failure:

| Record | What it is | Faithfulness | Citation accuracy | Coverage |
|---|---|---|---|---|
| ext-01 | right claim, right chunk | 1.000 | 1.000 | 1.000 |
| ext-02 | right chunk, wrong number | 0.000 | 0.000 | 1.000 |
| ext-03 | right claim, wrong chunk | 0.000 | 0.000 | 1.000 |
| ext-04 | right claim, no citation | 0.000 | n/a | 0.000 |

`results/scored.jsonl` keeps the reason for every rejection, so a failure is
actionable rather than a number:

```text
ext-02 | numbers not in cited chunk: 58.4
```

That is the whole loop: point it at your logs, read the reasons, fix the pipeline.
Citation accuracy is n/a on ext-04 rather than zero, because there was no citation to
judge; citation coverage is the metric that reports the gap.

If your pipeline does not emit inline citations at all, `--citation-mode all`
attributes every claim to every retrieved chunk: faithfulness becomes "supported by at
least one retrieved chunk" and citation accuracy is reported as n/a.

## The optional LLM judge

`--judge llm` (or `auto`, the default, which uses the LLM when a key exists) sends
each claim/chunk pair to any OpenAI-compatible chat endpoint and asks for
`{"supported": true|false, "reason": "..."}`. It is clearly marked in the run notes
and in `results.json`, and it is never required.

```bash
cp .env.example .env            # then fill in one of the keys
export GROQ_API_KEY=...         # free tier at https://console.groq.com
python3 -m rag_eval run --judge llm

# or a local model, no vendor involved:
export RAG_EVAL_JUDGE_API_KEY=ollama
export RAG_EVAL_JUDGE_BASE_URL=http://127.0.0.1:11434/v1
export RAG_EVAL_JUDGE_MODEL=llama3.1:8b
```

Answers are cached by prompt hash, so a rerun is free. Without a key the harness
prints one line saying the LLM path was skipped and continues with the deterministic
scorer.

**No LLM-judged numbers are reported in this repo**, because no provider key was
available where it was built. Do not read the tables above as LLM-judge results. The
code path itself was exercised end to end against a local OpenAI-compatible stub
server: the POST, the JSON parsing, the per-claim verdicts, the aggregation and the
cache all work. The Groq endpoint was never called.

## Repo layout

```
rag_eval/               the harness
  corpus.py             markdown -> documents -> stable sentence ids
  chunking.py           fixed window / sentence window / section aware
  retrieve.py           Okapi BM25, pure Python
  generate.py           the extractive baseline under test
  scoring.py            claim splitting, support rule, metrics
  judge.py              heuristic judge + optional LLM judge
  runner.py             one config end to end, plus bootstrap intervals
  report.py             results.json -> results.md
  cli.py                run / score / probes / gold-check / report
data/corpus/            16 markdown documents, 275 sentences (AR-3 service manual)
data/gold_set.json      35 hand-labelled questions
data/probes.json        14 hand-written claim/chunk pairs with expected verdicts
examples/               a 4-record JSONL showing the external scoring path
tests/                  46 unittest tests (package, CLI, judge stub, determinism)
results/                results.json, results.md, per-question traces
Dockerfile              one-command run, tests the suite at build time
requirements-dev.txt    ruff, mypy, pytest, pytest-cov, pre-commit
.pre-commit-config.yaml lint, format, types and whitespace hooks
CHANGELOG.md            release notes, v1.0.0
CONTRIBUTING.md         how to set up, what a good change looks like
SECURITY.md             what this project touches and how to report a problem
REPORT.md               the write-up: method, numbers, limits
```

## Development

```bash
pip install -r requirements-dev.txt
python3 -m unittest discover -s tests -q      # 46 tests
python3 -m pytest tests -q --cov=rag_eval     # 94% line coverage
ruff check . && ruff format --check .          # lint and format
python3 -m mypy                                # types, config in pyproject.toml
pre-commit install && pre-commit run --all-files
```

The harness itself needs nothing installed. `requirements-dev.txt` brings the tooling:
ruff, mypy, pytest, pytest-cov and pre-commit.

Coverage is line coverage over `rag_eval/`, measured with pytest-cov running the same
unittest suite: 94% at v1.0.0. What is left uncovered is defensive branches (an
unreadable file, malformed JSON, a judge server that returns 500) and `__main__.py`,
which only exists to call the CLI. `tests/test_cli.py` drives every subcommand end to
end and `tests/test_judge.py` exercises the LLM judge against a local stub server, so
no test needs a provider key.

## Docker

```bash
docker build -t rag-eval .
docker run --rm rag-eval                     # full comparison
docker run --rm rag-eval run --k 2 --configs section
```

The image runs the test suite at build time, so a broken build fails early. It is a
plain `python:3.12-slim` base with no dependencies to install. The image itself was
not built where this repo was written (no Docker daemon available there), so treat
`docker build` as the first thing to check on a new machine.

## Limits of the method

These are real and they bound what the numbers mean.

1. **The generator is not an LLM.** Answers are extractive: whole sentences copied
   from retrieved chunks with citation markers. That makes the run reproducible and
   cheap, and it means faithfulness is close to a ceiling under correct attribution.
   A paraphrasing or synthesising model would score lower, and the harness would
   catch it, but this run does not measure that.
2. **Support is decided lexically.** Paraphrase that shares few words ("take off the
   tool" against "remove the tool first") is scored unsupported. Probes measure this
   at 14/14 on the cases written, but they are 14 cases, and the 70% coverage
   threshold is a hand-set constant. Only negation *presence* is compared, not scope,
   so "not all" against "none" passes.
3. **The gold set is 35 questions on 275 sentences.** The confidence intervals are
   wide (roughly +/- 0.1 on the 0.9 metrics) and overlapping between configurations.
   Differences under about 0.05 in the table are not meaningful. One labeller, no
   inter-annotator agreement check.
4. **The corpus is one domain, written for this repo.** It is a synthetic service
   manual, not a customer corpus. Retrieval results on 16 documents say little about
   500, and BM25 is not what production systems use.
5. **The citation policies are a modelling choice.** `top1` is a stand-in for a lazy
   prompt and `source` for perfect attribution. Real systems sit between them, so
   treat the gap (about 0.30 faithfulness) as an upper bound on what citation
   discipline can cost.
6. **Recall@k is sentence level, not document level.** A chunk that contains the gold
   sentence anywhere counts, even if the surrounding context would confuse a reader.
7. **`key facts` is a keyword check.** It proves the numbers appear, not that they are
   attached to the right subject.

## License

MIT. See [LICENSE](LICENSE).
