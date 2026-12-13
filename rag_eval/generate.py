"""The answer generator under test.

This is an extractive baseline: it quotes whole sentences from the retrieved
chunks and attaches citation markers. It is deterministic, so the numbers in
results/ can be reproduced exactly.

Two citation policies, because they separate two questions:

top1    every claim cites the top ranked chunk. This is what a lazy pipeline
        (and a lot of LLM prompts) does: answer from the context, cite [1].
source  every claim cites the chunk the sentence actually came from.

top1 is the treatment. source is the ceiling control: if the scorer is working,
faithfulness under source should sit near 1.0.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .corpus import Sentence
from .retrieve import BM25Index, Hit
from .text import STOPWORDS, tokens


@dataclass
class GeneratedAnswer:
    answer: str
    claims: list[dict]
    policy: str


def _content(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS]


def answer_from_hits(
    question: str,
    hits: list[Hit],
    sentences: dict[str, Sentence],
    index: BM25Index,
    policy: str = "top1",
    max_claims: int = 3,
) -> GeneratedAnswer:
    if policy not in ("top1", "source"):
        raise ValueError(f"unknown citation policy {policy!r}")

    q_tokens = set(_content(question))
    candidates: dict[str, tuple[float, int, int, str]] = {}
    for hit in hits:
        for sid in hit.chunk.sentence_ids:
            sent = sentences.get(sid)
            if sent is None:
                continue
            sent_tokens = set(_content(sent.text))
            if len(sent_tokens) < 5:
                continue
            overlap = q_tokens & sent_tokens
            if not overlap:
                continue
            score = sum(index.idf_weight(t) for t in overlap) / math.sqrt(len(sent_tokens))
            prev = candidates.get(sid)
            if prev is None or score > prev[0]:
                candidates[sid] = (score, hit.rank, sent.index, sent.text)

    if not candidates:
        return GeneratedAnswer(answer="", claims=[], policy=policy)

    ranked = sorted(candidates.items(), key=lambda kv: (-kv[1][0], kv[1][1], kv[1][2]))
    chosen = ranked[:max_claims]
    chosen.sort(key=lambda kv: (kv[1][1], kv[1][2]))

    parts: list[str] = []
    claims: list[dict] = []
    for sid, (_, rank, _idx, text) in chosen:
        cite = 1 if policy == "top1" else rank
        parts.append(f"{text.rstrip()} [{cite}]")
        claims.append({"sid": sid, "text": text, "citation": cite, "chunk_rank": rank})
    return GeneratedAnswer(answer=" ".join(parts), claims=claims, policy=policy)
