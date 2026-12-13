import unittest

from rag_eval.corpus import load_corpus, split_sentences


class TestSentenceSplit(unittest.TestCase):
    def test_decimal_is_not_a_sentence_break(self) -> None:
        got = split_sentences("Charging stops at 54.6 V. The fan runs for 5 minutes.")
        self.assertEqual(len(got), 2)
        self.assertIn("54.6 V", got[0])

    def test_degree_unit_does_not_swallow_the_break(self) -> None:
        got = split_sentences("Charge between 5 °C and 40 °C. Discharge is allowed.")
        self.assertEqual(len(got), 2)
        self.assertTrue(got[1].startswith("Discharge"))

    def test_abbreviation_is_protected(self) -> None:
        got = split_sentences("Use grease, e.g. lithium complex. Do not mix bases.")
        self.assertEqual(len(got), 2)


class TestCorpus(unittest.TestCase):
    def setUp(self) -> None:
        self.docs = load_corpus()

    def test_corpus_loads(self) -> None:
        self.assertEqual(len(self.docs), 16)
        self.assertEqual(sum(len(d.sentences) for d in self.docs.values()), 275)

    def test_sentence_ids_are_unique_and_ordered(self) -> None:
        ids = [s.sid for d in self.docs.values() for s in d.sentences]
        self.assertEqual(len(ids), len(set(ids)))
        battery = self.docs["battery"]
        self.assertEqual(battery.sentences[0].sid, "battery#s1")
        self.assertEqual(battery.sentences[0].index, 1)

    def test_sections_cover_every_sentence(self) -> None:
        for doc in self.docs.values():
            covered = [i for _, indexes in doc.sections for i in indexes]
            self.assertEqual(sorted(covered), list(range(1, len(doc.sentences) + 1)))


if __name__ == "__main__":
    unittest.main()
