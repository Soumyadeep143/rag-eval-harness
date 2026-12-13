"""Optional LLM judge.

The harness is deterministic by default and needs no keys. If a free-tier API
key is present the same claim/chunk pairs can be sent to an LLM judge instead,
which catches paraphrase and implication that the lexical rule misses.

Supported providers are anything speaking the OpenAI chat-completions shape:

    GROQ_API_KEY=...            (free tier, https://console.groq.com)
    RAG_EVAL_JUDGE_API_KEY=...  (any OpenAI-compatible endpoint; set
    RAG_EVAL_JUDGE_BASE_URL=...  RAG_EVAL_JUDGE_MODEL=... as well, e.g. a local
                                 Ollama at http://127.0.0.1:11434/v1)

Results are cached on disk by prompt hash, so a re-run costs nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .scoring import Support, SupportFn, assess_support

SYSTEM_PROMPT = (
    "You are a strict retrieval-augmented-generation evaluator. You are given one "
    "claim and one chunk of retrieved context. Decide whether the chunk alone "
    "supports the claim. A claim is supported only if the chunk states the same "
    "fact: a number, unit, negation or entity that contradicts the chunk means "
    "not supported. Outside knowledge never counts. Reply with JSON only, "
    'exactly {"supported": true|false, "reason": "<short reason>"}.'
)


class HeuristicJudge:
    name = "heuristic"

    def __call__(self, claim: str, chunk_text: str) -> Support:
        return assess_support(claim, chunk_text)


class LLMJudge:
    name = "llm"

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.groq.com/openai/v1",
        model: str = "llama-3.3-70b-versatile",
        cache_path: Path | None = None,
        timeout: int = 45,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.cache_path = Path(cache_path) if cache_path else None
        self.cache: dict[str, dict[str, Any]] = {}
        self.calls = 0
        self.cache_hits = 0
        if self.cache_path and self.cache_path.exists():
            try:
                self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self.cache = {}

    def _key(self, claim: str, chunk_text: str) -> str:
        raw = f"{self.model}\n{claim}\n{chunk_text}".encode()
        return hashlib.sha256(raw).hexdigest()

    def _ask(self, claim: str, chunk_text: str) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"CLAIM:\n{claim}\n\nCHUNK:\n{chunk_text}",
                },
            ],
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        self.calls += 1
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body["choices"][0]["message"]["content"]
        return _parse_json(text)

    def __call__(self, claim: str, chunk_text: str) -> Support:
        key = self._key(claim, chunk_text)
        if key in self.cache:
            self.cache_hits += 1
            data = self.cache[key]
        else:
            try:
                data = self._ask(claim, chunk_text)
            except (urllib.error.URLError, KeyError, ValueError, TimeoutError) as exc:
                return Support(False, 0.0, [f"judge error: {exc}"])
            self.cache[key] = data
        supported = bool(data.get("supported"))
        return Support(supported, 1.0 if supported else 0.0, [str(data.get("reason", ""))])

    def save(self) -> None:
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(
                json.dumps(self.cache, indent=2, sort_keys=True), encoding="utf-8"
            )


def _parse_json(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"judge did not return JSON: {text[:120]!r}")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("judge returned JSON that is not an object")
    return data


def make_judge(kind: str = "auto", cache_path: Path | None = None) -> tuple[SupportFn, str]:
    """Return (judge, note). Never raises on a missing key: it falls back."""
    if kind == "heuristic":
        return HeuristicJudge(), "judge=heuristic (deterministic, offline)"
    if kind not in ("auto", "llm"):
        raise ValueError(f"unknown judge {kind!r}")

    api_key = os.environ.get("RAG_EVAL_JUDGE_API_KEY") or os.environ.get("GROQ_API_KEY")
    if not api_key:
        note = (
            "judge=heuristic: no RAG_EVAL_JUDGE_API_KEY or GROQ_API_KEY in the "
            "environment, so the LLM judge path was skipped"
        )
        if kind == "llm":
            note += " (asked for --judge llm, falling back rather than failing)"
        return HeuristicJudge(), note

    base_url = os.environ.get("RAG_EVAL_JUDGE_BASE_URL", "https://api.groq.com/openai/v1")
    model = os.environ.get("RAG_EVAL_JUDGE_MODEL", "llama-3.3-70b-versatile")
    judge = LLMJudge(api_key=api_key, base_url=base_url, model=model, cache_path=cache_path)
    return judge, f"judge=llm ({model} via {base_url})"
