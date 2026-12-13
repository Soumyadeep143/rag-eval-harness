# Contributing

Small, focused changes are welcome. This is an evaluation harness, so the bar is
evidence: a change that alters a score should come with a test that would fail
without it.

## Set up

```bash
git clone https://github.com/Soumyadeep143/rag-eval-harness.git
cd rag-eval-harness
pip install -r requirements-dev.txt
pre-commit install
```

The harness itself has no dependencies. `requirements-dev.txt` installs the tooling
only: ruff, mypy, pytest, pytest-cov and pre-commit.

## Before you push

```bash
python3 -m unittest discover -s tests -q
python3 -m pytest tests -q --cov=rag_eval
ruff check . && ruff format --check .
python3 -m mypy
python3 -m rag_eval gold-check
python3 -m rag_eval probes
```

All six should pass. `pre-commit run --all-files` runs the lint, format, type and
whitespace checks through the hooks.

## Changing the gold set

Gold labels are the ground truth every number in the README depends on, so they get
scrutiny:

- label whole sentences by id (`battery#s6`), not by text, so a corpus edit cannot
  silently move a label;
- every phrase in `must_mention` must appear in the gold sentences; `gold-check`
  enforces this;
- if you add questions, rerun `python3 -m rag_eval run` and update the results table,
  `results/results.md` and `REPORT.md`. The docs are expected to match the code, not
  the other way round.

## Changing the scorer

The support rule is the core of the harness. If you change a threshold, add a probe to
`data/probes.json` with the expected verdict and the reason, and say in the pull
request what the change does to the 14 existing probes. A scorer change that leaves
every probe agreeing is usually not worth merging.

## What is out of scope

- Paid services, API keys or network calls in the default path.
- Anything that makes a run non-deterministic: unseeded randomness, wall-clock time in
  a score, model calls outside the optional judge.
- Rewriting the corpus to make the numbers look better.

## Reporting a bug

Open an issue with the command you ran, the Python version, and the smallest input that
reproduces it. If a score looks wrong, include the claim, the cited chunk and what you
expected the verdict to be.
