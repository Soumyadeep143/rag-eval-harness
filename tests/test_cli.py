import contextlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_eval.cli import build_parser, main
from rag_eval.corpus import GOLD_PATH


def run_cli(argv: list[str]) -> int:
    """Run the CLI with its chatter captured, so the tests stay quiet."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return main(argv)


class TestParser(unittest.TestCase):
    def test_bare_invocation_defaults_to_run(self) -> None:
        parser = build_parser()
        args = parser.parse_args([])
        self.assertIsNone(args.command)

    def test_run_defaults(self) -> None:
        args = build_parser().parse_args(["run"])
        self.assertEqual(args.k, "2,3")
        self.assertEqual(args.judge, "auto")


class TestCommands(unittest.TestCase):
    def test_gold_check_passes(self) -> None:
        self.assertEqual(run_cli(["gold-check", "--gold", str(GOLD_PATH)]), 0)

    def test_gold_check_rejects_a_broken_label(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(
                json.dumps(
                    {
                        "questions": [
                            {
                                "id": "q1",
                                "question": "what?",
                                "gold_sentences": ["nope#s1"],
                                "must_mention": [],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(run_cli(["gold-check", "--gold", str(path)]), 2)

    def test_probes_all_agree(self) -> None:
        self.assertEqual(run_cli(["probes"]), 0)

    def test_run_writes_results_and_report(self) -> None:
        with TemporaryDirectory() as tmp:
            code = run_cli(
                [
                    "run",
                    "--configs",
                    "section",
                    "--policies",
                    "top1",
                    "--k",
                    "2",
                    "--limit",
                    "4",
                    "--out",
                    tmp,
                ]
            )
            self.assertEqual(code, 0)
            results = json.loads((Path(tmp) / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(results["configs"]), 1)
            self.assertEqual(results["meta"]["questions"], 4)
            self.assertTrue((Path(tmp) / "results.md").exists())
            self.assertTrue((Path(tmp) / "answers_section_top1_k2.jsonl").exists())

            self.assertEqual(run_cli(["report", "--results", str(Path(tmp) / "results.json")]), 0)

    def test_score_command_scores_the_example_logs(self) -> None:
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "scored.jsonl"
            code = run_cli(
                ["score", "--input", "examples/external_answers.jsonl", "--out", str(out)]
            )
            self.assertEqual(code, 0)
            rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[0]["faithfulness"], 1.0)
            self.assertEqual(rows[1]["faithfulness"], 0.0)
            self.assertIsNone(rows[3]["citation_accuracy"])

    def test_score_reports_a_missing_file(self) -> None:
        self.assertEqual(run_cli(["score", "--input", "/tmp/does-not-exist.jsonl"]), 2)


if __name__ == "__main__":
    unittest.main()
