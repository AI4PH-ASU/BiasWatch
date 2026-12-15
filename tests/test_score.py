"""Tests for biaswatch.score on a tiny synthetic gold set (no real data needed).

Run: python -m unittest discover tests
"""
import unittest

from biaswatch.score import match_predictions, metrics, parse_decision, score

GOLD = [
    {"key": "k1", "doi": "10.1/a", "pmid": "1", "title": "Paper A", "label": "Included", "split": "test"},
    {"key": "k2", "doi": "10.1/b", "pmid": "2", "title": "Paper B", "label": "Included", "split": "test"},
    {"key": "k3", "doi": "", "pmid": "3", "title": "Paper C", "label": "Excluded", "split": "test"},
    {"key": "k4", "doi": "", "pmid": "", "title": "Paper D: a study", "label": "Excluded", "split": "test"},
]


class TestScore(unittest.TestCase):
    def test_parse_decision(self):
        self.assertEqual(parse_decision("INCLUDE"), "I")
        self.assertEqual(parse_decision(" Excluded "), "E")
        self.assertEqual(parse_decision("uncertain"), "U")
        self.assertIsNone(parse_decision("{broken json"))

    def test_metrics_known_values(self):
        m = metrics([True, True, False, False], [True, False, True, False])
        self.assertEqual((m["TP"], m["FN"], m["FP"], m["TN"]), (1, 1, 1, 1))
        self.assertAlmostEqual(m["recall"], 0.5)
        self.assertAlmostEqual(m["specificity"], 0.5)
        self.assertAlmostEqual(m["kappa"], 0.0)
        self.assertAlmostEqual(m["WSS"], 0.0)

    def test_match_by_each_id_and_missing(self):
        preds = [
            {"doi": "https://doi.org/10.1/A", "decision": "Included"},  # by DOI, case and URL ignored
            {"pmid": "3", "decision": "Excluded"},                      # by PMID
            {"title": "paper d - A study!", "decision": "Uncertain"},  # by normalised title
            {"key": "nope", "decision": "Included"},                    # matches nothing
        ]
        d, unmatched = match_predictions(GOLD, preds)
        self.assertEqual(d, {"k1": "I", "k2": None, "k3": "E", "k4": "U"})
        self.assertEqual(unmatched, 1)

    def test_routed_vs_strict(self):
        res = score(GOLD, {"k1": "I", "k2": None, "k3": "E", "k4": "U"})
        self.assertEqual(res["counts"], {"Included": 1, "Excluded": 1, "Uncertain": 1, "missing": 1})
        # routed: k2 (missing) and k4 (uncertain) count as Included
        self.assertEqual((res["routed"]["TP"], res["routed"]["FP"]), (2, 1))
        # strict: they count as Excluded
        self.assertEqual((res["strict"]["TP"], res["strict"]["FN"]), (1, 1))
        self.assertAlmostEqual(res["include_all"]["recall"], 1.0)


if __name__ == "__main__":
    unittest.main()
