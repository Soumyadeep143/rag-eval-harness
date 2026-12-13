import unittest

from rag_eval.chunking import chunk_corpus
from rag_eval.corpus import GOLD_PATH, load_corpus, sentence_index
from rag_eval.judge import HeuristicJudge, make_judge
from rag_eval.report import table
from rag_eval.retrieve import BM25Index
from rag_eval.runner import load_questions, run_config, validate_gold


class TestRetrieval(unittest.TestCase):
    def test_charging_question_finds_the_charging_chunk(self) -> None:
        docs = load_corpus()
        index = BM25Index(chunk_corpus(docs, "section"))
        hits = index.search("at what voltage does charging stop", k=1)
        self.assertIn("battery#s6", hits[0].chunk.sentence_ids)


class TestGoldSet(unittest.TestCase):
    def test_gold_set_matches_corpus(self) -> None:
        docs = load_corpus()
        problems = validate_gold(load_questions(GOLD_PATH), docs)
        self.assertEqual(problems, [])


class TestDeterminism(unittest.TestCase):
    def test_two_runs_agree(self) -> None:
        docs = load_corpus()
        sentences = sentence_index(docs)
        questions = load_questions(GOLD_PATH)[:8]
        first = run_config("section", questions, docs, sentences, k=2)
        second = run_config("section", questions, docs, sentences, k=2)
        self.assertEqual(first["metrics"], second["metrics"])
        self.assertEqual(
            [q["answer"] for q in first["per_question"]],
            [q["answer"] for q in second["per_question"]],
        )


class TestJudgeFallback(unittest.TestCase):
    def test_auto_without_key_falls_back_to_heuristic(self) -> None:
        import os

        saved = {k: os.environ.pop(k, None) for k in ("GROQ_API_KEY", "RAG_EVAL_JUDGE_API_KEY")}
        try:
            judge, note = make_judge("llm")
            self.assertIsInstance(judge, HeuristicJudge)
            self.assertIn("no RAG_EVAL_JUDGE_API_KEY", note)
        finally:
            for key, value in saved.items():
                if value is not None:
                    os.environ[key] = value


class TestReport(unittest.TestCase):
    def test_table_has_one_row_per_config(self) -> None:
        docs = load_corpus()
        sentences = sentence_index(docs)
        questions = load_questions(GOLD_PATH)[:3]
        results = {
            "meta": {
                "documents": 1,
                "sentences": 1,
                "questions": 3,
                "k": [2],
                "judge": "heuristic",
                "generated_at": "now",
                "notes": [],
            },
            "configs": [run_config("section", questions, docs, sentences, k=2)],
        }
        rendered = table(results)
        self.assertIn("| Chunking |", rendered)
        self.assertEqual(len(rendered.strip().splitlines()), 3)


if __name__ == "__main__":
    unittest.main()
