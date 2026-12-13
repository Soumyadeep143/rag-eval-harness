# rag-eval-harness

A small evaluation harness for retrieval-augmented generation. It takes any set of
`(question, retrieved chunks, generated answer)` and scores two things people
actually get burned by:

- **faithfulness**: is every claim in the answer supported by the chunk it cites?
- **citation accuracy**: does the cited chunk really support the sentence it is
  attached to?

It also ships a hand-labelled gold set, three chunking strategies over the same
16-document corpus, and a CLI that runs the whole comparison end to end. Scoring is
deterministic and needs no API key. An optional LLM judge plugs in when a free-tier
key is present and falls back to the deterministic scorer when it is not.

Everything here is the Python standard library. There is nothing to install.

## Why this exists

RAG demos usually stop at "it answered". The interesting question is whether the
answer is grounded, and whether the citation points at the passage that actually
supports it. Both fail quietly: a plausible sentence with a wrong `[2]` looks
exactly like a correct one until someone checks by hand. This harness makes that
check cheap and repeatable, and uses it to answer a practical question: does the
chunking strategy change answer quality, or only the size of the prompt?

## The rubric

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

**Metrics.**

| Metric | Definition |
|---|---|
| Faithfulness | supported claims / claims. A claim with several citations counts as supported if at least one of them supports it. A claim with no citation cannot be supported. |
| Citation accuracy | supported citations / citations. Skipped when a record has no citations at all. |
| Citation coverage | claims carrying at least one citation / claims. |
| Recall@k | share of the hand-labelled gold sentences that appear in at least one retrieved chunk. |
| All gold found | share of questions where recall@k is 1.0. |
| MRR | 1 / rank of the first retrieved chunk containing a gold sentence. |
| Key facts | share of the question's required phrases present in the answer (stemmed token match). |
| Ctx tokens/q | whitespace tokens handed to the generator per question. The cost side of the trade. |

Intervals are percentile bootstraps over questions (1000 resamples, seed 13).

**Why a deterministic rule and not a model.** A judge you cannot inspect is hard to
trust and expensive to rerun. The rule above is explainable, costs nothing, and
never drifts between runs. Its cost is recall: it misses paraphrase and implication.
`probes` measures exactly that, and the LLM judge path exists for when lexical
matching is not enough.

## Repo layout

```
rag_eval/           the harness
  corpus.py         markdown -> documents -> stable sentence ids
  chunking.py       fixed window / sentence window / section aware
  retrieve.py       Okapi BM25, pure Python
  generate.py       the extractive baseline under test
  scoring.py        claim splitting, support rule, metrics
  judge.py          heuristic judge + optional LLM judge
  runner.py         one config end to end, plus bootstrap intervals
  report.py         results.json -> results.md
  cli.py            run / score / probes / gold-check / report
data/corpus/        16 markdown documents, 275 sentences (AR-3 service manual)
data/gold_set.json  35 hand-labelled questions
data/probes.json    14 hand-written claim/chunk pairs with expected verdicts
examples/           a 4-record JSONL showing the external scoring path
tests/              29 unittest tests
results/            results.json, results.md, per-question traces
REPORT.md           the write-up: method, numbers, limits
```

## How to run

```bash
python3 -m rag_eval              # full comparison, default k = 2 and 3
python3 -m rag_eval run --k 2,4  # pick your own retrieval budget
python3 -m rag_eval gold-check   # validate the gold set against the corpus
python3 -m rag_eval probes       # check the scorer against hand-labelled probes
python3 -m rag_eval score --input examples/external_answers.jsonl
python3 -m rag_eval report       # re-render results.md from results.json
python3 -m unittest discover -s tests -q
```

`run` writes `results/results.json`, `results/results.md` and one
`results/answers_<strategy>_<policy>_k<N>.jsonl` per configuration, so every number
in the table can be traced back to the answer that produced it. The whole comparison
takes about 1.5 seconds.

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

Chunk sizes: fixed 42 chunks (avg 96 tokens, max 120), sentence 69 (avg 60, max 90),
section 76 (avg 51, max 96).

Two citation policies, because they separate two different questions:

- `top1`: every claim cites the top ranked chunk. This is the lazy pipeline, and the
  one most prompts produce when they say "cite your sources" without a schema.
- `source`: every claim cites the chunk the sentence came from. This is the ceiling
  control: it shows what the scorer reports when attribution is correct.

Read it like this:

- **Chunking barely moves retrieval recall** on this corpus (0.90 to 0.94), because
  BM25 over 16 documents already finds the right document. What it does move is
  context cost: at k=3, section chunking needs 156 tokens per question against 313
  for fixed windows, for the same or slightly better answer quality.
- **Section chunking gives the best answers per token** at k=3: recall 0.943, all
  gold found 0.943, key facts 0.890, on half the context of fixed windows.
- **Fixed windows lose claims to their own boundaries.** Under `source`, faithfulness
  is 0.943 (k=2) and 0.948 (k=3) instead of 1.000. The cause is visible in
  `results/answers_fixed_source_k2.jsonl`: the window ends mid-sentence, so the
  quoted sentence contains words the retrieved text never showed. Sentence and
  section chunking score 1.000 for the same reason they never cut a sentence.
- **Citation discipline costs more than chunking.** Sending everything to `[1]`
  drops faithfulness to 0.63 to 0.73 across every configuration. That is a bigger
  effect than any chunking choice here, and it is the failure a harness like this
  exists to catch.
- **Fine chunks retrieve slightly better, then waste the advantage.** Fixed windows
  have the best recall at k=1 (0.819, from an earlier run at k=1) and the worst key
  fact score, because a 120-token window holds one fact and the answer needs two.

## Using it on your own logs

`score` takes JSONL, one record per line:

```json
{"id": "ext-01", "question": "...", "chunks": [{"chunk_id": "c1", "text": "..."}], "answer": "Sentence. [1] Another sentence. [2]"}
```

`chunks` are 1-based: `[2]` refers to the second chunk. `citation_mode` can be set
per record, or with `--citation-mode all` for pipelines that do not emit inline
citations; in that mode every claim is attributed to every chunk, faithfulness
becomes "supported by at least one retrieved chunk", and citation accuracy is
reported as n/a.

`examples/external_answers.jsonl` has four records: one correct, one hallucinated
number, one wrong citation index, one missing citation. The harness scores them
faithfulness 0.250, citation accuracy 0.333 (n=3 records with citations), citation
coverage 0.750.

## The optional LLM judge

`--judge llm` (or `auto`, the default, which uses the LLM when a key exists) sends
each claim/chunk pair to any OpenAI-compatible chat endpoint and asks for
`{"supported": true|false, "reason": "..."}`. It is clearly marked in the run notes
and in `results.json`, and it is never required:

```bash
export GROQ_API_KEY=...            # free tier
python3 -m rag_eval run --judge llm
# or a local model, no key vendor involved:
export RAG_EVAL_JUDGE_API_KEY=ollama
export RAG_EVAL_JUDGE_BASE_URL=http://127.0.0.1:11434/v1
export RAG_EVAL_JUDGE_MODEL=llama3.1:8b
```

Answers are cached by prompt hash, so a rerun is free. Without a key the harness
prints one line saying the LLM path was skipped and continues with the
deterministic scorer.

**No LLM-judged numbers are reported in this repo**, because no provider key was
available where it was built. Do not read the tables above as LLM-judge results. The
code path itself was exercised end to end against a local OpenAI-compatible stub
server: the POST, the JSON parsing, the per-claim verdicts, the aggregation and the
cache all work. The Groq endpoint was never called.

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
7. **`key facts` is a keyword check.** It proves the numbers appear, not that they
   are attached to the right subject.

## Reproducibility

Every number in this README comes from `python3 -m rag_eval run` in this repo. The
scorer is deterministic, the retriever is deterministic, the generator is
deterministic, and the bootstrap is seeded, so a rerun on the same corpus gives
identical output. `results/results.json` holds the machine-readable version,
including the per-question answers and the reason each unsupported claim failed.
