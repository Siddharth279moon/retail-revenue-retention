"""Small hand-checkable fixtures for review ranking and probability measures."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from phase_e1_metrics import month_metrics, review_budget, review_selection


class ReviewMetricTests(unittest.TestCase):
    def test_floor_budget_and_supported_fixed_counts(self):
        self.assertEqual(review_budget(19, fraction=.1), 1)
        self.assertEqual(review_budget(20, fraction=.1), 2)
        self.assertEqual(review_budget(3, fraction=.1), 1)
        self.assertIsNone(review_budget(19, fixed_count=100))

    def test_inactivity_precision_recall_and_id_ties(self):
        # All scores tie. Customer A wins the one-account budget.
        result = review_selection([1, 0, 0], [.5, .5, .5], ["C", "B", "A"], fraction=.34)
        self.assertEqual(result["selected_indices"].tolist(), [2])
        self.assertEqual(result["found_inactive"], 1)
        self.assertEqual(result["precision"], 1.0)
        self.assertEqual(result["recall"], .5)

    def test_probability_mapping_and_ranking_direction(self):
        labels = np.array([0, 1, 0, 1])
        probabilities = np.array([.1, .9, .2, .8])
        result = month_metrics(labels, 1 - probabilities, ["A", "B", "C", "D"], probabilities)
        self.assertEqual(result["top_10pct_found_inactive"], 1)
        self.assertEqual(result["top_10pct_precision"], 1.0)
        self.assertAlmostEqual(result["brier_repeat"], .025)
        with self.assertRaises(ValueError):
            month_metrics(labels, probabilities, ["A", "B", "C", "D"], probabilities)


if __name__ == "__main__":
    unittest.main()
