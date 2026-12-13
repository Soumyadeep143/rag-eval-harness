"""Runs one chunking configuration end to end: index, retrieve, answer, score."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from .chunking import DESCRIPTIONS, chunk_corpus
from .corpus import Document, Sentence, sentence_index
from .generate import answer_from_hits
from .retrieve import BM25Index
from .scoring import DEFAULT_COVERAGE_THRESHOLD, Support, SupportFn, score_record
from .text import content_tokens

METRICS = (
    "retrieval_recall",
    "all_gold_found",
    "mrr",
    "must_mention_recall",
    "faithfulness",
    "citation_accuracy",
    "citation_coverage",
    "context_tokens",
)


def bootstrap_ci(
    values: list[float], iters: int = 1000, seed: int = 13, alpha: float = 0.05
) -> tuple[float, float, float]:
    """Mean with a percentile bootstrap interval. Seeded, so it is reproducible."""
    clean = [v for v in values if v is not None]
    if not clean:
        return (0.0, 0.0, 0.0)
    mean = sum(clean) / len(clean)
    if len(clean) == 1:
        return (mean, mean, mean)
    rng = random.Random(seed)
    means = []
    n = len(clean)
    for _ in range(iters):
        means.append(sum(clean[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    lo = means[int((alpha / 2) * iters)]
    hi = means[int((1 - alpha / 2) * iters) - 1]
    return (mean, lo, hi)


def mentions(answer: str, phrases: list[str]) -> tuple[int, list[str]]:
    """How many required phrases the answer actually contains.

    Matching is on stemmed content tokens so that '2 hours' matches 'two hours'
    and 'takes' matches 'take'. It does not check that the phrase is attached to
    the right number, only that the words are there.
    """
    answer_tokens = set(content_tokens(answer))
    missing = []
    hit = 0
    for phrase in phrases:
        need = set(content_tokens(phrase))
        if need and need <= answer_tokens:
            hit += 1
        else:
            missing.append(phrase)
    return hit, missing


def run_config(
    strategy: str,
    questions: list[dict],
    docs: dict[str, Document],
    sentences: dict[str, Sentence],
    k: int = 4,
    policy: str = "top1",
    max_claims: int = 3,
    threshold: float = DEFAULT_COVERAGE_THRESHOLD,
    support_fn: SupportFn | None = None,
) -> dict:
    chunks = chunk_corpus(docs, strategy)
    index = BM25Index(chunks)

    def default_support(claim: str, chunk_text: str) -> Support:
        from .scoring import assess_support

        return assess_support(claim, chunk_text, threshold)

    support = support_fn or default_support

    per_question: list[dict] = []
    for q in questions:
        hits = index.search(q["question"], k=k)
        retrieved = [sid for hit in hits for sid in hit.chunk.sentence_ids]
        retrieved_set = set(retrieved)
        gold = set(q["gold_sentences"])
        recall = len(gold & retrieved_set) / len(gold) if gold else 0.0
        mrr = 0.0
        for hit in hits:
            if set(hit.chunk.sentence_ids) & gold:
                mrr = 1.0 / hit.rank
                break

        gen = answer_from_hits(
            q["question"], hits, sentences, index, policy=policy, max_claims=max_claims
        )
        chunk_texts = [hit.chunk.text for hit in hits]
        score = score_record(
            q["question"], gen.answer, chunk_texts, support_fn=support, citation_mode="inline"
        )
        hit_count, missing = mentions(gen.answer, q.get("must_mention", []))

        per_question.append(
            {
                "id": q["id"],
                "question": q["question"],
                "retrieved_chunks": [h.chunk.chunk_id for h in hits],
                "retrieved_sentences": retrieved,
                "gold_sentences": q["gold_sentences"],
                "retrieval_recall": round(recall, 4),
                "all_gold_found": 1.0 if recall == 1.0 else 0.0,
                "mrr": round(mrr, 4),
                "must_mention_recall": round(
                    hit_count / len(q["must_mention"]) if q.get("must_mention") else 1.0, 4
                ),
                "missing_mentions": missing,
                "answer": gen.answer,
                "claims": gen.claims,
                "context_tokens": sum(h.chunk.token_count for h in hits),
                "score": score.to_dict(),
                "faithfulness": round(score.faithfulness, 4),
                "citation_accuracy": (
                    round(score.citation_accuracy, 4)
                    if score.citation_accuracy is not None
                    else None
                ),
                "citation_coverage": round(score.citation_coverage, 4),
            }
        )

    aggregates = {}
    for metric in METRICS:
        values = [row[metric] for row in per_question if row[metric] is not None]
        mean, lo, hi = bootstrap_ci(values)
        aggregates[metric] = {
            "mean": round(mean, 4),
            "ci_low": round(lo, 4),
            "ci_high": round(hi, 4),
            "n": len(values),
        }

    return {
        "strategy": strategy,
        "description": DESCRIPTIONS[strategy],
        "policy": policy,
        "k": k,
        "threshold": threshold,
        "chunk_count": len(chunks),
        "avg_chunk_tokens": round(sum(c.token_count for c in chunks) / len(chunks), 1),
        "max_chunk_tokens": max(c.token_count for c in chunks),
        "metrics": aggregates,
        "per_question": per_question,
    }


def load_questions(path: Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data["questions"]
    if not isinstance(data, list):
        raise ValueError(f"{path}: expected a list of questions")
    return data


def validate_gold(questions: list[dict], docs: dict[str, Document]) -> list[str]:
    """Check the gold set against the corpus. Returns a list of problems."""
    sentences = sentence_index(docs)
    problems: list[str] = []
    seen_ids: set[str] = set()
    for q in questions:
        qid = q.get("id", "?")
        if qid in seen_ids:
            problems.append(f"{qid}: duplicate id")
        seen_ids.add(qid)
        if not q.get("question"):
            problems.append(f"{qid}: empty question")
        gold = q.get("gold_sentences") or []
        if not gold:
            problems.append(f"{qid}: no gold sentences")
        for sid in gold:
            if sid not in sentences:
                problems.append(f"{qid}: unknown sentence id {sid}")
        known = " ".join(sentences[s].text for s in gold if s in sentences)
        gold_tokens = set(content_tokens(known))
        for phrase in q.get("must_mention", []):
            need = set(content_tokens(phrase))
            if not need <= gold_tokens:
                problems.append(
                    f"{qid}: must_mention {phrase!r} is not supported by its gold sentences"
                )
    return problems
