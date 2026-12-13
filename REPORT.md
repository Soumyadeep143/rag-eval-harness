# Report: what three chunking strategies cost and buy

This is the write-up that goes with the harness. Every number below was produced by
`python3 -m rag_eval run` in this repo on 13 Dec 2026, and the per-question traces
that back them are in `results/`.

## Question

The same 16-document service manual, three ways of cutting it into chunks, one
retrieval budget. Does the chunking strategy change the quality of the answers, or
only the size of the prompt? And how much does citation discipline matter compared
with either?

## Method

- **Corpus.** 16 markdown documents, 275 sentences, an AR-3 robot arm service manual
  written for this repo: safety, battery, calibration, error codes, maintenance,
  firmware, network, end effector, warranty, specs, installation, vision, conveyor,
  spares, certification, glossary.
- **Gold set.** 35 questions, hand-labelled against the corpus by sentence id, with
  the key numbers a complete answer must contain. `gold-check` verifies that every
  label points at a real sentence and that every required phrase appears in the gold
  sentences.
- **Chunking.** `fixed` is a 120-token sliding window with 20-token overlap that cuts
  mid-sentence. `sentence` is 5-sentence windows with 1-sentence overlap. `section`
  is one chunk per markdown section with the heading breadcrumb kept and a 180-token
  cap, splitting only at sentence boundaries.
- **Retrieval.** Okapi BM25, k = 2 and k = 3.
- **Generator.** Extractive baseline: the three highest scoring sentences from the
  retrieved chunks, quoted verbatim with citation markers. Two citation policies:
  `top1` (everything cites the top chunk) and `source` (each claim cites its own
  chunk).
- **Scoring.** The support rule in the README: 70% content-token coverage, every
  number must appear in the cited chunk, negation parity with the closest sentence.

## Results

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

## What the numbers say

**Section chunking is the best answer per token.** At k=3 it leads on recall (0.943),
on questions where every gold sentence was retrieved (0.943), and on key facts
(0.890), while handing the generator 156 tokens per question against 313 for fixed
windows. Half the context, better answers. That is the result I would defend.

**Fixed windows break their own facts.** Under correct attribution (`source`), fixed
windows score 0.943 and 0.948 faithfulness where the other two strategies score
1.000. The mechanism is visible in the traces: the 120-token window ends mid-sentence,
so the quoted sentence carries words the retrieved text never contained. Five claims
out of 105 fail this way at k=2. A chunker that cuts sentences cannot support a claim
that needs the whole sentence, and the scorer says so.

**Fine granularity wins retrieval, then loses on answers.** At k=1 fixed windows have
the best recall (0.819 against 0.790 for sentence and 0.771 for section, from
`--k 1`). More, smaller chunks means the exact matching paragraph ranks first. By k=3
that advantage is gone and the key-fact score is the worst of the three, because one
fact per chunk is not enough to answer a two-fact question.

**Citation discipline is the big lever.** Sending every claim to `[1]` drops
faithfulness to 0.63 to 0.73 in every configuration. No chunking choice in this study
moves the number by that much. If a pipeline gets one thing right, it should be
attributing each sentence to the chunk it came from.

**Retrieval is not the bottleneck here.** Recall@k sits between 0.90 and 0.94 for all
three strategies. On 16 documents BM25 finds the right document almost always, so the
differences are about what the retrieved text looks like, not whether it was found.
That is a property of this corpus size, not a general finding.

## What I do not trust

- **The generator is extractive, not an LLM.** Faithfulness 1.000 under `source` is a
  control, not a claim about model quality. It shows the scorer behaves when
  attribution is correct. A paraphrasing model would produce lower numbers and this
  run does not measure them.
- **The differences are small against the noise.** Bootstrap 95% intervals are about
  +/- 0.1 at n=35. The section-over-fixed gap in key facts (0.890 against 0.809) sits
  inside the interval overlap. The context-cost gap (2x) does not.
- **Lexical support misses paraphrase.** Probes agree with my hand labels on 14 of 14
  cases, but those 14 were written by the same person who set the 70% threshold. That
  is a sanity check, not validation on unseen data.
- **One labeller, one corpus, one domain.** No inter-annotator agreement, no second
  document set, no adversarial questions.
- **The LLM judge was only run against a stub.** The request, parsing, aggregation and
  cache were verified against a local OpenAI-compatible stub server, but no real
  provider was called, so there are no LLM-judged numbers here and no evidence about
  how a real judge would score these claims.

## Next

1. Swap the extractive generator for a real model behind the same interface and rerun.
   The interesting number is how far faithfulness falls when the answer is paraphrased.
2. Grow the gold set to ~150 questions and add a second labeller, so the intervals
   tighten enough to separate the configurations.
3. Add an embedding retriever next to BM25, to check whether the chunking effect
   survives when retrieval is semantic rather than lexical.
4. Score a real production log with `score --input`, which needs no changes to the
   harness: question, retrieved chunks and the answer as it was shown to a user.
