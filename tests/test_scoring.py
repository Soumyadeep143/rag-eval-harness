import unittest

from rag_eval.scoring import assess_support, score_record, split_answer

CHUNK = (
    "A full charge from 20 percent takes 2 hours with the 900 W charger. "
    "Charging stops automatically at 54.6 V and the charger enters float mode."
)


class TestSplitAnswer(unittest.TestCase):
    def test_marker_after_full_stop_belongs_to_that_sentence(self) -> None:
        claims = split_answer("Charging stops at 54.6 V. [1] The fan runs for 5 minutes. [2]")
        self.assertEqual(len(claims), 2)
        self.assertEqual(claims[0].citations, [1])
        self.assertEqual(claims[1].citations, [2])

    def test_marker_before_full_stop(self) -> None:
        claims = split_answer("The fan runs for 5 minutes [2].")
        self.assertEqual(claims[0].citations, [2])

    def test_trailing_source_list_attaches_to_last_sentence(self) -> None:
        claims = split_answer("The arm has six axes. Sources [1][2]")
        self.assertEqual(claims[0].citations, [1, 2])


class TestSupport(unittest.TestCase):
    def test_verbatim_is_supported(self) -> None:
        self.assertTrue(assess_support("Charging stops automatically at 54.6 V.", CHUNK).supported)

    def test_wrong_number_is_not_supported(self) -> None:
        result = assess_support("Charging stops automatically at 58.4 V.", CHUNK)
        self.assertFalse(result.supported)
        self.assertTrue(any("58.4" in r for r in result.reasons))

    def test_number_words_match_digits(self) -> None:
        self.assertTrue(assess_support("A full charge takes two hours.", CHUNK).supported)

    def test_dropped_negation_is_caught(self) -> None:
        chunk = "Never store the pack in a room above 35 °C."
        self.assertFalse(
            assess_support("The pack can be stored in a room above 35 °C.", chunk).supported
        )

    def test_unrelated_chunk_is_not_supported(self) -> None:
        chunk = "The electric gripper delivers up to 140 N of grip force per jaw."
        self.assertFalse(assess_support("Charging stops at 54.6 V.", chunk).supported)


class TestScoreRecord(unittest.TestCase):
    def test_correct_citation_scores_one(self) -> None:
        score = score_record("q", "Charging stops automatically at 54.6 V. [1]", [CHUNK])
        self.assertEqual(score.faithfulness, 1.0)
        self.assertEqual(score.citation_accuracy, 1.0)
        self.assertEqual(score.citation_coverage, 1.0)

    def test_wrong_citation_index_scores_zero(self) -> None:
        score = score_record(
            "q",
            "Charging stops automatically at 54.6 V. [2]",
            [CHUNK, "The gripper jaw stroke is 40 mm total."],
        )
        self.assertEqual(score.faithfulness, 0.0)
        self.assertEqual(score.citation_accuracy, 0.0)

    def test_missing_citation_costs_coverage_not_accuracy(self) -> None:
        score = score_record("q", "Charging stops automatically at 54.6 V.", [CHUNK])
        self.assertEqual(score.citation_coverage, 0.0)
        self.assertEqual(score.faithfulness, 0.0)
        self.assertIsNone(score.citation_accuracy)
        self.assertIn("no citation", score.claims[0].reasons[0])

    def test_citation_mode_all_attributes_every_claim(self) -> None:
        score = score_record(
            "q",
            "Charging stops automatically at 54.6 V.",
            [CHUNK],
            citation_mode="all",
        )
        self.assertEqual(score.faithfulness, 1.0)
        self.assertIsNone(score.citation_accuracy)

    def test_empty_answer_does_not_crash(self) -> None:
        score = score_record("q", "", [CHUNK])
        self.assertEqual(score.faithfulness, 0.0)
        self.assertTrue(score.notes)


if __name__ == "__main__":
    unittest.main()
