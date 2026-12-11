import unittest

import numpy as np

from train_sales_regression import fit_feature_encoder, fit_ridge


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
