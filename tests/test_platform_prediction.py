import unittest
from dataclasses import replace

import numpy as np

from src.modeling.platform_prediction import PS4Predictor
from src.modeling.split_model_data import REGION_TARGETS
from src.modeling.train_sales_regression import fit_ridge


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

    def test_additional_platform_uses_its_own_evidence_without_relabelling_ps4(self):
        vita_evidence = {target: {"records": 37} for target in REGION_TARGETS}
        predictor = replace(self.predictor, additional_evidence={"psv": vita_evidence})

        vita = predictor.predict(2017, "Action", platform="PS Vita")
        ps4 = predictor.predict(2017, "Action", platform="PS4")

        self.assertEqual(vita["input"]["console_key"], "psv")
        self.assertEqual(vita["platform_holdout_evidence"], vita_evidence)
        self.assertNotIn("ps4_holdout_evidence", vita)
        self.assertEqual(ps4["ps4_holdout_evidence"], self.predictor.evidence)
        self.assertEqual(predictor.platforms, ("ps4", "psv"))

    def test_uses_the_selected_platform_and_year_to_route_to_the_right_fit(self):
        from src.modeling.platform_prediction import HistoricalPredictor

        xbox_evidence = {target: {"records": 43} for target in REGION_TARGETS}
        old_window = replace(
            self.predictor,
            medians=dict.fromkeys(REGION_TARGETS, 0.35),
            evidence={},
            additional_evidence={"x360": xbox_evidence},
            training_years=(2000, 2009),
            evaluation_years=(2010, 2012),
        )
        historical = HistoricalPredictor((old_window, self.predictor), (), ())

        self.assertEqual(historical.platforms, ("ps4", "x360"))
        self.assertEqual(historical.years_for("Xbox 360"), (2010, 2011, 2012))
        xbox = historical.predict(2011, "Action", platform="Xbox 360")
        self.assertEqual(xbox["training_release_years_inclusive"], [2000, 2009])
        self.assertEqual(xbox["evaluated_release_years_inclusive"], [2010, 2012])
        self.assertEqual(xbox["median_baseline"]["sales_million"]["jp_sales"], "0.350000")
        self.assertEqual(xbox["platform_holdout_evidence"], xbox_evidence)
        self.assertEqual(historical.predict(2017, "Action"), self.predictor.predict(2017, "Action"))
        with self.assertRaisesRegex(ValueError, "Xbox 360"):
            historical.predict(2017, "Action", platform="Xbox 360")

    def test_rejects_a_report_that_omits_an_eligible_platform(self):
        from src.modeling.evaluate_platform_holdouts import evaluate_platforms
        from src.modeling.platform_prediction import read_platform_evidence

        release = {"console_key": "ps4", "genre": "Action", "publisher": "", "developer": "",
                   **dict.fromkeys(REGION_TARGETS, "0.1")}
        training = [{**release, "release_year": "2009", "record_id": f"train-{i}"} for i in range(10)]
        holdout = [{**release, "release_year": "2010", "record_id": f"test-{i}"} for i in range(30)]
        evidence = evaluate_platforms(training, holdout)
        evidence["supported_platforms"].clear()

        with self.assertRaisesRegex(ValueError, "eligible platforms"):
            read_platform_evidence({"train": training, "test": holdout}, evidence, report_name="fixture")
