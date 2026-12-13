import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from rag_eval.judge import LLMJudge, _parse_json, make_judge

CLAIM = "Charging stops automatically at 54.6 V."
CHUNK = "Charging stops automatically at 54.6 V and the charger enters float mode."


class _StubHandler(BaseHTTPRequestHandler):
    """A stand-in for any OpenAI-compatible chat-completions endpoint."""

    supported = True
    fail = False
    calls = 0

    def do_POST(self) -> None:
        type(self).calls += 1
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        if type(self).fail:
            self.send_response(500)
            self.end_headers()
            return
        payload = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {"supported": type(self).supported, "reason": "stub verdict"}
                        )
                    }
                }
            ]
        }
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


class StubServer:
    def __init__(self) -> None:
        self.server = HTTPServer(("127.0.0.1", 0), _StubHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> str:
        _StubHandler.calls = 0
        _StubHandler.fail = False
        _StubHandler.supported = True
        self.thread.start()
        address = cast(tuple[str, int], self.server.server_address)
        return f"http://{address[0]}:{address[1]}/v1"

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


class TestLLMJudge(unittest.TestCase):
    def test_reads_a_supported_verdict(self) -> None:
        with StubServer() as base_url:
            judge = LLMJudge(api_key="test", base_url=base_url, model="stub")
            result = judge(CLAIM, CHUNK)
            self.assertTrue(result.supported)
            self.assertEqual(_StubHandler.calls, 1)

    def test_reads_an_unsupported_verdict(self) -> None:
        with StubServer() as base_url:
            _StubHandler.supported = False
            judge = LLMJudge(api_key="test", base_url=base_url, model="stub")
            self.assertFalse(judge(CLAIM, CHUNK).supported)

    def test_caches_identical_pairs(self) -> None:
        with StubServer() as base_url:
            judge = LLMJudge(api_key="test", base_url=base_url, model="stub")
            judge(CLAIM, CHUNK)
            judge(CLAIM, CHUNK)
            self.assertEqual(_StubHandler.calls, 1)
            self.assertEqual(judge.cache_hits, 1)

    def test_server_error_is_a_failed_verdict_not_a_crash(self) -> None:
        with StubServer() as base_url:
            _StubHandler.fail = True
            judge = LLMJudge(api_key="test", base_url=base_url, model="stub")
            result = judge(CLAIM, CHUNK)
            self.assertFalse(result.supported)
            self.assertIn("judge error", result.reasons[0])

    def test_cache_survives_a_reload(self) -> None:
        with StubServer() as base_url, TemporaryDirectory() as tmp:
            cache = Path(tmp) / "judge_cache.json"
            judge = LLMJudge(api_key="test", base_url=base_url, model="stub", cache_path=cache)
            judge(CLAIM, CHUNK)
            judge.save()
            calls_before = _StubHandler.calls
            again = LLMJudge(api_key="test", base_url=base_url, model="stub", cache_path=cache)
            self.assertTrue(again(CLAIM, CHUNK).supported)
            self.assertEqual(_StubHandler.calls, calls_before)

    def test_make_judge_uses_the_environment(self) -> None:
        with StubServer() as base_url:
            saved = {
                k: os.environ.get(k)
                for k in ("RAG_EVAL_JUDGE_API_KEY", "RAG_EVAL_JUDGE_BASE_URL", "GROQ_API_KEY")
            }
            try:
                os.environ.pop("GROQ_API_KEY", None)
                os.environ["RAG_EVAL_JUDGE_API_KEY"] = "test"
                os.environ["RAG_EVAL_JUDGE_BASE_URL"] = base_url
                judge, note = make_judge("llm")
                self.assertIsInstance(judge, LLMJudge)
                self.assertIn("judge=llm", note)
            finally:
                for key, value in saved.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value


class TestParseJson(unittest.TestCase):
    def test_extracts_json_from_chatter(self) -> None:
        self.assertEqual(_parse_json('verdict: {"supported": true}'), {"supported": True})

    def test_rejects_a_non_object(self) -> None:
        with self.assertRaises(ValueError):
            _parse_json("[1, 2, 3]")

    def test_rejects_text_without_json(self) -> None:
        with self.assertRaises(ValueError):
            _parse_json("no json here")


if __name__ == "__main__":
    unittest.main()
