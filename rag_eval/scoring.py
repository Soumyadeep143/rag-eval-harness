"""Deterministic scoring of an answer against the chunks it cites.

Two metrics:

faithfulness      of the claims in the answer, how many are supported by the
                  chunk they cite. A claim with several citations counts as
                  supported when at least one of them supports it.
citation accuracy of the inline citations, how many point at a chunk that
                  actually supports the sentence they are attached to.

Support is decided by a fixed, inspectable rule (see assess_support), not by a
model. The rule is deliberately conservative about numbers and negation, which
are where retrieval-augmented answers usually go wrong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from .corpus import split_sentences
from .text import content_tokens, negation_tokens, number_tokens, tokens

DEFAULT_COVERAGE_THRESHOLD = 0.70

_CITATION_RE = re.compile(r"\[(\d+)\]")


@dataclass
class Support:
    supported: bool
    coverage: float
    reasons: list[str] = field(default_factory=list)


@dataclass
class Claim:
    text: str
    citations: list[int]


@dataclass
class ClaimScore:
    text: str
    citations: list[int]
    supported: bool
    coverage: float
    reasons: list[str]


@dataclass
class RecordScore:
    faithfulness: float
    citation_accuracy: Optional[float]
    citation_coverage: float
    claims: list[ClaimScore]
    notes: list[str]

    def to_dict(self) -> dict:
        return {
            "faithfulness": self.faithfulness,
            "citation_accuracy": self.citation_accuracy,
            "citation_coverage": self.citation_coverage,
            "claim_count": len(self.claims),
            "claims": [
                {
                    "text": c.text,
                    "citations": c.citations,
                    "supported": c.supported,
                    "coverage": round(c.coverage, 4),
                    "reasons": c.reasons,
                }
                for c in self.claims
            ],
            "notes": self.notes,
        }


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """Character spans of the sentences in text, whitespace trimmed off the ends."""
    spans: list[tuple[int, int]] = []

    def push(a: int, b: int) -> None:
        while a < b and text[a].isspace():
            a += 1
        while b > a and text[b - 1].isspace():
            b -= 1
        if b > a:
            spans.append((a, b))

    start = 0
    for i, ch in enumerate(text):
        if ch in ".!?":
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if nxt == "" or nxt.isspace():
                push(start, i + 1)
                start = i + 1
    push(start, len(text))
    return spans


def split_answer(answer: str) -> list[Claim]:
    """Split an answer into claims and attach each inline [n] marker to the
    sentence it belongs to. A marker may sit before the full stop, after it, or
    in a trailing source list at the end of the answer."""
    markers: list[tuple[int, int, int]] = [
        (m.start(), m.end(), int(m.group(1))) for m in _CITATION_RE.finditer(answer)
    ]
    cleaned_chars: list[str] = []
    marker_positions: list[tuple[int, int]] = []  # (position in cleaned text, citation)
    i = 0
    mi = 0
    while i < len(answer):
        if mi < len(markers) and i == markers[mi][0]:
            marker_positions.append((len(cleaned_chars), markers[mi][2]))
            i = markers[mi][1]
            mi += 1
            continue
        cleaned_chars.append(answer[i])
        i += 1
    cleaned = "".join(cleaned_chars)
    spans = _sentence_spans(cleaned)

    assigned: dict[tuple[int, int], list[int]] = {s: [] for s in spans}
    for pos, cite in marker_positions:
        target = None
        for start, end in spans:  # marker inside the sentence
            if start < pos < end:
                target = (start, end)
                break
        if target is None:  # marker in the gap after a sentence
            previous = [s for s in spans if s[1] <= pos]
            if previous:
                target = max(previous, key=lambda s: s[1])
        if target is None:  # marker before the first sentence
            following = [s for s in spans if s[0] >= pos]
            if following:
                target = min(following, key=lambda s: s[0])
        if target is not None:
            assigned[target].append(cite)

    claims: list[Claim] = []
    for start, end in spans:
        text = " ".join(cleaned[start:end].split())
        text = re.sub(r"\s+([.,;:!?])", r"\1", text)
        if not text:
            continue
        claims.append(Claim(text=text, citations=sorted(set(assigned[(start, end)]))))

    # A trailing fragment with no sentence ending ("Sources [1][2]") is not a
    # claim; its citations belong to the sentence before it.
    while len(claims) > 1:
        last = claims[-1]
        if last.text.endswith((".", "!", "?")) or len(content_tokens(last.text)) > 2:
            break
        claims[-2].citations = sorted(set(claims[-2].citations) | set(last.citations))
        claims.pop()
    return claims


def _best_sentence(claim_tokens: set[str], chunk_text: str) -> Optional[str]:
    best = None
    best_ratio = 0.0
    for sent in split_sentences(chunk_text):
        st = set(content_tokens(sent))
        if not st:
            continue
        ratio = len(claim_tokens & st) / len(claim_tokens)
        if ratio > best_ratio:
            best, best_ratio = sent, ratio
    if best_ratio < 0.3:
        return None
    return best


def assess_support(
    claim: str, chunk_text: str, threshold: float = DEFAULT_COVERAGE_THRESHOLD
) -> Support:
    """Decide whether chunk_text supports claim.

    Three checks, all of them cheap and all of them explainable:

    1. lexical coverage - at least `threshold` of the claim's content tokens
       must appear in the chunk (stemmed, stop words dropped);
    2. numeric fidelity - every number in the claim must appear in the chunk,
       because a wrong number is the failure that matters most;
    3. negation parity - the claim and its best matching chunk sentence must
       agree on whether a negation is present, so "not" cannot be dropped or
       added silently.
    """
    claim_tokens = set(content_tokens(claim))
    if not claim_tokens:
        return Support(False, 0.0, ["claim has no content tokens"])

    chunk_set = set(content_tokens(chunk_text))
    matched = claim_tokens & chunk_set
    coverage = len(matched) / len(claim_tokens)

    reasons: list[str] = []
    if coverage < threshold:
        missing = sorted(claim_tokens - chunk_set)
        reasons.append(
            f"coverage {coverage:.2f} < {threshold:.2f}; missing: {', '.join(missing[:6])}"
        )

    chunk_numbers = set(number_tokens(chunk_text))
    missing_numbers = [n for n in number_tokens(claim) if n not in chunk_numbers]
    if missing_numbers:
        reasons.append("numbers not in cited chunk: " + ", ".join(missing_numbers))

    best = _best_sentence(claim_tokens, chunk_text)
    if best is not None:
        if bool(negation_tokens(claim)) != bool(negation_tokens(best)):
            reasons.append("negation differs from the closest cited sentence")

    return Support(not reasons, coverage, reasons)


SupportFn = Callable[[str, str], Support]


def score_record(
    question: str,
    answer: str,
    chunks: list[str],
    support_fn: SupportFn = assess_support,
    citation_mode: str = "inline",
) -> RecordScore:
    """Score one (question, chunks, answer) triple.

    chunks are 1-based: a [2] marker refers to chunks[1].
    citation_mode="all" is for pipelines that do not emit inline citations: every
    claim is attributed to every retrieved chunk and citation accuracy is not
    reported.
    """
    notes: list[str] = []
    claims = split_answer(answer)
    if not claims:
        return RecordScore(0.0, None, 0.0, [], ["answer contained no claims"])

    if citation_mode == "all":
        for claim in claims:
            claim.citations = list(range(1, len(chunks) + 1))
        notes.append("citation_mode=all: every claim attributed to every chunk")

    claim_scores: list[ClaimScore] = []
    citation_total = 0
    citation_supported = 0
    for claim in claims:
        supports: list[Support] = []
        for cite in claim.citations:
            if 1 <= cite <= len(chunks):
                supports.append(support_fn(claim.text, chunks[cite - 1]))
            else:
                supports.append(
                    Support(False, 0.0, [f"citation [{cite}] has no matching chunk"])
                )
        if not supports:
            claim_scores.append(
                ClaimScore(claim.text, claim.citations, False, 0.0, ["claim has no citation"])
            )
            continue
        for sup in supports:
            citation_total += 1
            citation_supported += 1 if sup.supported else 0
        best = max(supports, key=lambda s: (s.supported, s.coverage))
        claim_scores.append(
            ClaimScore(
                claim.text,
                claim.citations,
                best.supported,
                best.coverage,
                best.reasons if not best.supported else [],
            )
        )

    supported_claims = sum(1 for c in claim_scores if c.supported)
    faithfulness = supported_claims / len(claim_scores)
    cited = sum(1 for c in claim_scores if c.citations)
    citation_coverage = cited / len(claim_scores)
    if citation_mode == "all" or citation_total == 0:
        # no citations to judge: coverage reports the gap, accuracy is n/a
        citation_accuracy = None
    else:
        citation_accuracy = citation_supported / citation_total
    return RecordScore(
        faithfulness=faithfulness,
        citation_accuracy=citation_accuracy,
        citation_coverage=citation_coverage,
        claims=claim_scores,
        notes=notes,
    )
