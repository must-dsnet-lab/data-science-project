import unittest

from src.modeling.evaluate_median_baseline import summarize_baseline


class MedianBaselineTests(unittest.TestCase):
    def test_fits_each_median_without_its_validation_titles(self):
        # The two phi rows map to the same fold. The other titles cover one fold each.
        training = [
            {"record_id": "phi-ps3", "title_group": "phi", "na_sales": "0.0"},
            {"record_id": "phi-ps4", "title_group": "phi", "na_sales": "2.0"},
            {"record_id": "eta", "title_group": "eta", "na_sales": "4.0"},
            {"record_id": "delta", "title_group": "delta", "na_sales": "6.0"},
            {"record_id": "alpha", "title_group": "alpha", "na_sales": "8.0"},
            {"record_id": "beta", "title_group": "beta", "na_sales": "10.0"},
            {"record_id": "missing", "title_group": "omega", "na_sales": ""},
        ]

        summary = summarize_baseline(training)

        self.assertEqual(summary["observed_target_records"], 6)
        self.assertEqual(summary["observed_title_groups"], 5)
        self.assertEqual(summary["zero_target_records"], 1)
        self.assertEqual(summary["full_training_median_million"], "5.000000")
        first_fold = summary["folds"][0]
        self.assertEqual(first_fold["fit_records"], 4)
        self.assertEqual(first_fold["validation_records"], 2)
        self.assertEqual(first_fold["validation_title_groups"], 1)
        self.assertEqual(first_fold["median_million"], "7.000000")
        self.assertEqual(first_fold["mae_million"], "6.000000")
        self.assertEqual(summary["validation_mae_million"], "4.333333")

    def test_rejects_an_empty_validation_fold(self):
        training = [{"record_id": "only", "title_group": "phi", "na_sales": "1.0"}]
        with self.assertRaisesRegex(ValueError, "fold"):
            summarize_baseline(training)
