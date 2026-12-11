import unittest

import numpy as np

from platform_prediction import PS4Predictor
from split_model_data import REGION_TARGETS
from train_sales_regression import fit_ridge


class PlatformPredictionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        training_row = {
            "console_key": "ps4", "genre": "Action", "release_year": "2015",
            "publisher": "Small Studio", "developer": "",
        }
        scores = [0.113379, 0.036645, 0.113091, 0.045891]
        cls.predictor = PS4Predictor(
            models={target: fit_ridge([training_row], np.array([score]))
                    for target, score in zip(REGION_TARGETS, scores, strict=True)},
            medians=dict(zip(REGION_TARGETS, [0.12, 0.04, 0.04, 0.01], strict=True)),
            genres=("Action",),
            evidence={target: {"records": 2} for target in REGION_TARGETS},
            dataset_version="fixture",
        )

    def test_prediction_preserves_optional_metadata_and_lists_each_tied_leader(self):
        result = self.predictor.predict(2017, " action ", publisher="New Studio")

        self.assertEqual(result["input"], {
            "console_key": "ps4", "genre": "Action", "release_year": "2017",
            "publisher": "New Studio", "developer": "",
        })
        self.assertEqual(result["ridge"]["sales_million"], {
            "na_sales": "0.113379", "jp_sales": "0.036645",
            "pal_sales": "0.113091", "other_sales": "0.045891",
        })
        self.assertEqual(result["ridge"]["leading_regions"], ["na_sales", "pal_sales"])
        self.assertEqual(result["median_baseline"]["leading_regions"], ["na_sales"])

        blank = self.predictor.predict(2017, "Action")
        self.assertEqual(blank["input"]["publisher"], "")
        self.assertEqual(blank["input"]["developer"], "")

    def test_rejects_inputs_outside_the_validated_release_settings(self):
        with self.assertRaisesRegex(ValueError, "2016"):
            self.predictor.predict(2024, "Action")
        with self.assertRaisesRegex(ValueError, "PS4"):
            self.predictor.predict(2017, "Action", platform="X360")
        with self.assertRaisesRegex(ValueError, "genre"):
            self.predictor.predict(2017, "Unknown genre")
