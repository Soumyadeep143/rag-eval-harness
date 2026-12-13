import unittest

from rag_eval.chunking import CHUNKERS, chunk_corpus
from rag_eval.corpus import Document, load_corpus


class TestChunkers(unittest.TestCase):
    docs: dict[str, Document]

    @classmethod
    def setUpClass(cls) -> None:
        cls.docs = load_corpus()

    def test_every_sentence_is_reachable_in_every_strategy(self) -> None:
        for strategy in CHUNKERS:
            chunks = chunk_corpus(self.docs, strategy)
            covered = {sid for c in chunks for sid in c.sentence_ids}
            expected = {s.sid for d in self.docs.values() for s in d.sentences}
            self.assertEqual(covered, expected, f"{strategy} lost sentences")

    def test_fixed_windows_respect_the_token_budget(self) -> None:
        for chunk in chunk_corpus(self.docs, "fixed"):
            self.assertLessEqual(len(chunk.text.split()), 120)

    def test_sentence_windows_never_cut_a_sentence(self) -> None:
        sentences = {s.sid: s.text for d in self.docs.values() for s in d.sentences}
        for chunk in chunk_corpus(self.docs, "sentence"):
            for sid in chunk.sentence_ids:
                self.assertIn(sentences[sid], chunk.text)

    def test_section_chunks_carry_a_breadcrumb(self) -> None:
        for chunk in chunk_corpus(self.docs, "section"):
            self.assertIn(">", chunk.text)
            self.assertTrue(chunk.section)

    def test_chunk_ids_are_unique(self) -> None:
        for strategy in CHUNKERS:
            ids = [c.chunk_id for c in chunk_corpus(self.docs, strategy)]
            self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
