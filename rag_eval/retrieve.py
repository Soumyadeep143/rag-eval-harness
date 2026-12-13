"""Okapi BM25 over chunks. No embeddings, no API keys, no network."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .chunking import Chunk
from .text import tokens


@dataclass
class Hit:
    chunk: Chunk
    score: float
    rank: int


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = list(chunks)
        self.k1 = k1
        self.b = b
        self.docs = [tokens(c.text) for c in self.chunks]
        self.lengths = [len(d) for d in self.docs]
        self.avg_len = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.tf: list[dict[str, int]] = []
        df: dict[str, int] = {}
        for doc in self.docs:
            counts: dict[str, int] = {}
            for tok in doc:
                counts[tok] = counts.get(tok, 0) + 1
            self.tf.append(counts)
            for tok in counts:
                df[tok] = df.get(tok, 0) + 1
        n = len(self.chunks)
        self.idf = {
            tok: math.log(1 + (n - freq + 0.5) / (freq + 0.5)) for tok, freq in df.items()
        }
        self._default_idf = math.log(1 + (n + 0.5) / 0.5) if n else 0.0

    def score(self, query: str) -> list[float]:
        q_tokens = [t for t in tokens(query) if t in self.idf]
        scores = []
        for i, counts in enumerate(self.tf):
            s = 0.0
            norm = self.k1 * (1 - self.b + self.b * (self.lengths[i] / (self.avg_len or 1)))
            for tok in q_tokens:
                freq = counts.get(tok, 0)
                if not freq:
                    continue
                s += self.idf[tok] * (freq * (self.k1 + 1)) / (freq + norm)
            scores.append(s)
        return scores

    def search(self, query: str, k: int = 4) -> list[Hit]:
        scores = self.score(query)
        order = sorted(range(len(self.chunks)), key=lambda i: (-scores[i], self.chunks[i].chunk_id))
        hits = []
        for rank, i in enumerate(order[:k], start=1):
            hits.append(Hit(chunk=self.chunks[i], score=round(scores[i], 6), rank=rank))
        return hits

    def idf_weight(self, token: str) -> float:
        return self.idf.get(token, self._default_idf)
