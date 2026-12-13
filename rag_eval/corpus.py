"""Corpus loading and sentence segmentation.

Sentence ids are the unit of gold labelling, so they have to be stable across
runs: they are derived from the file name plus the 1-based position of the
sentence inside that document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CORPUS_DIR = DATA_DIR / "corpus"
GOLD_PATH = DATA_DIR / "gold_set.json"
PROBES_PATH = DATA_DIR / "probes.json"
RESULTS_DIR = ROOT / "results"

_ABBREV = ("e.g.", "i.e.", "etc.", "vs.", "approx.", "no.", "fig.", "sec.", "dr.")
_DOT = "\u2024"  # placeholder that is not a sentence terminator


def split_sentences(text: str) -> list[str]:
    """Split prose into sentences, protecting abbreviations and decimals."""
    text = text.strip()
    if not text:
        return []
    protected = text
    for ab in _ABBREV:
        protected = protected.replace(ab, ab.replace(".", _DOT))
    protected = re.sub(
        r"(\d)\.(\d)", lambda m: m.group(1) + _DOT + m.group(2), protected
    )
    # Protect single-letter initials ("J. Smith") but not unit suffixes ("54.6 V.").
    source = protected

    def _protect(match: re.Match) -> str:
        before = match.start(1) - 1
        while before >= 0 and source[before] == " ":
            before -= 1
        if before >= 0 and (source[before].isdigit() or source[before] == "\u00b0"):
            return match.group(0)
        return match.group(1) + _DOT

    protected = re.sub(r"(?<![\w\u00b0])([A-Z])\.(?=\s)", _protect, protected)
    parts = re.split(r"(?<=[.!?])\s+", protected)
    return [p.replace(_DOT, ".").strip() for p in parts if p.strip()]


@dataclass
class Sentence:
    sid: str
    doc_id: str
    index: int
    text: str
    section: str


@dataclass
class Document:
    doc_id: str
    title: str
    sentences: list[Sentence] = field(default_factory=list)
    sections: list[tuple[str, list[int]]] = field(default_factory=list)

    def sentence(self, index: int) -> Sentence:
        return self.sentences[index - 1]


def parse_document(path: Path) -> Document:
    doc_id = path.stem
    title = doc_id
    sentences: list[Sentence] = []
    sections: list[tuple[str, list[int]]] = []
    section = "body"
    para: list[str] = []

    def add(text: str) -> None:
        if not sections:
            sections.append((section, []))
        index = len(sentences) + 1
        sentences.append(
            Sentence(
                sid=f"{doc_id}#s{index}",
                doc_id=doc_id,
                index=index,
                text=text,
                section=section,
            )
        )
        sections[-1][1].append(index)

    def flush() -> None:
        nonlocal para
        if para:
            for sent in split_sentences(" ".join(para)):
                add(sent)
            para = []

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            flush()
            section = line[3:].strip()
            sections.append((section, []))
            continue
        if line.startswith("# "):
            flush()
            title = line[2:].strip()
            continue
        if not line.strip():
            flush()
            continue
        if line.lstrip().startswith("- "):
            flush()
            item = line.lstrip()[2:].strip().rstrip(".")
            add(item + ".")
            continue
        para.append(line.strip())
    flush()
    return Document(doc_id=doc_id, title=title, sentences=sentences, sections=sections)


def load_corpus(corpus_dir: Path | None = None) -> dict[str, Document]:
    corpus_dir = corpus_dir or CORPUS_DIR
    docs = {}
    for path in sorted(corpus_dir.glob("*.md")):
        doc = parse_document(path)
        docs[doc.doc_id] = doc
    if not docs:
        raise FileNotFoundError(f"no .md documents found in {corpus_dir}")
    return docs


def sentence_index(docs: dict[str, Document]) -> dict[str, Sentence]:
    return {s.sid: s for doc in docs.values() for s in doc.sentences}


def all_sentences(docs: dict[str, Document]) -> list[Sentence]:
    out: list[Sentence] = []
    for doc in docs.values():
        out.extend(doc.sentences)
    return out
