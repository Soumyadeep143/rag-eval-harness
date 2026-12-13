"""Three chunking strategies over the same documents.

Each strategy returns chunks that carry the sentence ids they cover, which is
what lets the harness line a chunk up against the gold sentence labels later.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .corpus import Document, Sentence


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    text: str
    sentence_ids: tuple[str, ...]
    strategy: str
    section: str = ""

    @property
    def token_count(self) -> int:
        return len(self.text.split())


def _sentence_lookup(doc: Document) -> dict[str, Sentence]:
    return {s.sid: s for s in doc.sentences}


def fixed_window(doc: Document, max_tokens: int = 120, overlap: int = 20) -> list[Chunk]:
    """Naive sliding window over whitespace tokens.

    Cuts sentences in half and has no idea what a section is. This is the
    baseline most tutorials use, and it is here to be beaten.
    """
    if overlap >= max_tokens:
        raise ValueError("overlap must be smaller than max_tokens")
    tokens: list[str] = []
    owner: list[str] = []
    for sent in doc.sentences:
        for tok in sent.text.split():
            tokens.append(tok)
            owner.append(sent.sid)
    chunks: list[Chunk] = []
    step = max_tokens - overlap
    start = 0
    idx = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        sids: list[str] = []
        for sid in owner[start:end]:
            if sid not in sids:
                sids.append(sid)
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}:fixed:{idx:03d}",
                doc_id=doc.doc_id,
                text=" ".join(tokens[start:end]),
                sentence_ids=tuple(sids),
                strategy="fixed",
            )
        )
        idx += 1
        if end == len(tokens):
            break
        start += step
    return chunks


def sentence_window(doc: Document, window: int = 5, overlap: int = 1) -> list[Chunk]:
    """Whole sentences only, grouped in fixed-size windows with a small overlap."""
    if overlap >= window:
        raise ValueError("overlap must be smaller than window")
    chunks: list[Chunk] = []
    step = window - overlap
    start = 0
    idx = 0
    sents = doc.sentences
    while start < len(sents):
        group = sents[start : start + window]
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}:sent:{idx:03d}",
                doc_id=doc.doc_id,
                text=" ".join(s.text for s in group),
                sentence_ids=tuple(s.sid for s in group),
                strategy="sentence",
                section=group[0].section,
            )
        )
        idx += 1
        if start + window >= len(sents):
            break
        start += step
    return chunks


def section_aware(doc: Document, max_tokens: int = 180) -> list[Chunk]:
    """One chunk per markdown section, with the document and section title
    prepended as a breadcrumb. Long sections are split at sentence boundaries
    and every part keeps the breadcrumb, so a fact never loses its heading.
    """
    chunks: list[Chunk] = []
    idx = 0
    for heading, indexes in doc.sections:
        if not indexes:
            continue
        breadcrumb = f"{doc.title} > {heading}."
        sents = [doc.sentence(i) for i in indexes]
        buf: list[Sentence] = []
        size = len(breadcrumb.split())

        def emit(group: list[Sentence], crumb: str = breadcrumb, sect: str = heading) -> None:
            nonlocal idx
            if not group:
                return
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}:sect:{idx:03d}",
                    doc_id=doc.doc_id,
                    text=crumb + " " + " ".join(s.text for s in group),
                    sentence_ids=tuple(s.sid for s in group),
                    strategy="section",
                    section=sect,
                )
            )
            idx += 1

        for sent in sents:
            n = len(sent.text.split())
            if buf and size + n > max_tokens:
                emit(buf)
                buf, size = [], len(breadcrumb.split())
            buf.append(sent)
            size += n
        emit(buf)
    return chunks


Chunker = Callable[..., list[Chunk]]

CHUNKERS: dict[str, Chunker] = {
    "fixed": fixed_window,
    "sentence": sentence_window,
    "section": section_aware,
}

DESCRIPTIONS = {
    "fixed": "120-token sliding window, 20-token overlap, cuts mid-sentence",
    "sentence": "5-sentence windows, 1-sentence overlap, never splits a sentence",
    "section": "one chunk per markdown section, heading breadcrumb kept, 180-token cap",
}


def chunk_corpus(docs: dict[str, Document], strategy: str) -> list[Chunk]:
    try:
        chunker: Chunker = CHUNKERS[strategy]
    except KeyError:
        raise ValueError(f"unknown strategy {strategy!r}; choose from {sorted(CHUNKERS)}") from None
    chunks: list[Chunk] = []
    for doc_id in sorted(docs):
        chunks.extend(chunker(docs[doc_id]))
    return chunks
