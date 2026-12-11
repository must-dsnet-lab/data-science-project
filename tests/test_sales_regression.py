import unittest

import numpy as np

from src.modeling.train_sales_regression import fit_feature_encoder, fit_ridge, summarize_regression


def metadata(**changes):
    return {
        "console_key": "ps4", "genre": "Action", "publisher": "Small Studio",
        "developer": "", "release_year": "2014", **changes,
    }


class SalesRegressionTests(unittest.TestCase):
    def test_encodes_unfamiliar_and_rare_categories_without_learning_from_validation(self):
        training = [metadata() for _ in range(10)] + [metadata(publisher="Rare Publisher")]
        encoder = fit_feature_encoder(training)

        early_rare = metadata(publisher="Rare Publisher", release_year="2016")
        unseen = metadata(publisher="Unseen Publisher", release_year="2016")
        missing = metadata(publisher="", release_year="2016")
        encoded = encoder.transform([early_rare, unseen, missing])
        columns = {name: index for index, name in enumerate(encoder.feature_names)}

        self.assertNotIn("publisher=Rare Publisher", columns)
        self.assertNotIn("publisher=Unseen Publisher", columns)
        np.testing.assert_array_equal(encoded[0], encoded[1])
        np.testing.assert_array_equal(encoded[:, columns["publisher [rare or unseen]"]], [1, 1, 0])
        np.testing.assert_array_equal(encoded[:, columns["publisher [missing]"]], [0, 0, 1])
        np.testing.assert_array_equal(encoded[:, columns["console_key=ps4"]], [1, 1, 1])
        np.testing.assert_array_equal(encoded[:, columns["release_year_standardized"]], [2, 2, 2])

    def test_constant_labels_leave_intercept_unpenalized_and_ignore_outcome_columns(self):
        training = [metadata() for _ in range(10)]
        model = fit_ridge(training, np.full(len(training), 1.25))
        first = metadata(na_sales="0.0", total_sales="1.0", critic_score="7.3")
        second = metadata(na_sales="24.0", total_sales="32.0", critic_score="10")

        np.testing.assert_allclose(model.predict([first, second]), [1.25, 1.25])
        np.testing.assert_array_equal(model.encoder.transform([first]), model.encoder.transform([second]))

    def test_scores_ps4_japan_labels_with_a_baseline_fitted_on_all_platforms(self):
        rows = [
            metadata(record_id="a", title_group="phi", jp_sales="0.0", na_sales="90.0"),
            metadata(record_id="b", title_group="phi", jp_sales="2.0", na_sales="90.0"),
            metadata(record_id="c", title_group="eta", jp_sales="4.0", na_sales="90.0", console_key="ps3"),
            metadata(record_id="d", title_group="delta", jp_sales="6.0", na_sales="90.0", console_key="ps3"),
            metadata(record_id="e", title_group="alpha", jp_sales="8.0", na_sales="90.0", console_key="x360"),
            metadata(record_id="f", title_group="beta", jp_sales="10.0", na_sales="90.0", console_key="x360"),
            metadata(record_id="g", title_group="omega", jp_sales="", na_sales="90.0"),
        ]

        result = summarize_regression(rows, "jp_sales", include_ps4=True)

        self.assertEqual(result["observed_target_records"], 6)
        self.assertEqual(result["full_training_median_million"], "5.000000")
        self.assertEqual(result["ps4_validation"]["records"], 2)
        self.assertEqual(result["ps4_validation"]["title_groups"], 1)
        self.assertEqual(result["ps4_validation"]["median_mae_million"], "6.000000")
        revised_na = [{**row, "na_sales": "1000.0"} for row in rows]
        self.assertEqual(summarize_regression(revised_na, "jp_sales", include_ps4=True), result)
