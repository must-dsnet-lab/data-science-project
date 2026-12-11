import unittest

import numpy as np

from src.modeling.evaluate_ps4_holdout import error_metrics, leading_region, score_leaders


class PS4HoldoutTests(unittest.TestCase):
    def test_error_metrics_use_the_mean_of_held_out_actual_sales_for_r_squared(self):
        metrics = error_metrics(np.array([1.0, 3.0]), np.array([0.0, 0.0]))
        self.assertEqual(metrics, {"mae_million": "2.000000", "rmse_million": "2.236068", "r2": "-4.000000"})
        self.assertIsNone(error_metrics(np.array([1.0, 1.0]), np.array([1.0, 2.0]))["r2"])

    def test_reports_top_ties_at_the_same_resolution_as_recorded_sales(self):
        self.assertIsNone(leading_region([0.014, 0.005, 0.0, 0.0]))
        self.assertEqual(leading_region([0.014, 0.004, 0.0, 0.0]), "na_sales")

    def test_excludes_actual_ties_and_keeps_predicted_ties_in_the_accuracy_denominator(self):
        actual = ["na_sales", "jp_sales", None, "other_sales"]
        predicted = ["na_sales", None, "other_sales", "na_sales"]

        result = score_leaders(actual, predicted)

        self.assertEqual(result["correct_on_unique_actual"], 1)
        self.assertEqual(result["predicted_ties"], 1)
        self.assertEqual(result["predicted_ties_on_unique_actual"], 1)
        self.assertEqual(result["accuracy_pct"], "33.333333")
        self.assertEqual(result["correct_by_actual_region"]["na_sales"], 1)
