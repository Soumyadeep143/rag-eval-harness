"""Tokenisation helpers shared by retrieval and scoring.

Everything here is deterministic and standard-library only, so two runs of the
harness on the same inputs produce byte-identical numbers.
"""

from __future__ import annotations

import re

# A deliberately small stop list. Content words carry the support signal; function
# words only add noise to the overlap ratios.
STOPWORDS = frozenset(
    """
    a an the and or but if then than that this these those there here
    is are was were be been being am
    do does did doing done
    have has had having
    i you he she it we they them their its his her our your
    of in on at to for from by with without into onto over under about
    as so such not no nor can could may might must shall should will would
    up down out off again further once only very too also just
    which who whom whose what when where why how all any both each few more
    most other some own same s t
    """.split()
)

NEGATIONS = frozenset("not no never cannot without none neither nor prohibited disallowed".split())

NUMBER_WORDS = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "thirteen": "13",
    "fourteen": "14",
    "fifteen": "15",
    "sixteen": "16",
    "seventeen": "17",
    "eighteen": "18",
    "nineteen": "19",
    "twenty": "20",
    "thirty": "30",
    "forty": "40",
    "fifty": "50",
    "sixty": "60",
    "seventy": "70",
    "eighty": "80",
    "ninety": "90",
    "hundred": "100",
    "thousand": "1000",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")
_NUM_RE = re.compile(r"^\d+(?:\.\d+)?$")


def tokens(text: str) -> list[str]:
    """Lowercase word tokens. Keeps dotted, slashed and hyphenated runs intact."""
    return _TOKEN_RE.findall(text.lower())


def stem(token: str) -> str:
    """A crude suffix stripper. Good enough to match 'charging' to 'charge'.

    It is not a Porter stemmer and it does not try to be: both sides of every
    comparison go through the same function, so consistency matters more than
    linguistic correctness.
    """
    t = token
    for suf in ("ingly", "edly", "ly"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            t = t[: -len(suf)]
            break
    for suf in ("ies", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3 and not t.endswith("ss"):
            t = t[: -len(suf)]
            break
    for suf in ("ing", "ed"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            t = t[: -len(suf)]
            break
    if len(t) >= 5 and t.endswith("e"):
        t = t[:-1]
    return t


def normalize(token: str) -> str:
    """Map number words to digits, then stem."""
    if token in NUMBER_WORDS:
        return NUMBER_WORDS[token]
    if _NUM_RE.match(token):
        return token
    return stem(token)


def content_tokens(text: str) -> list[str]:
    """Stemmed, stop-word-free tokens. Numbers survive (they are the usual lie)."""
    out = []
    for tok in tokens(text):
        if tok in STOPWORDS:
            continue
        out.append(normalize(tok))
    return out


def number_tokens(text: str) -> list[str]:
    """Every numeric quantity in the text, with number words folded to digits."""
    out = []
    for tok in tokens(text):
        norm = NUMBER_WORDS.get(tok, tok)
        if _NUM_RE.match(norm):
            out.append(norm)
    return out


def negation_tokens(text: str) -> set[str]:
    return {t for t in tokens(text) if t in NEGATIONS}
