import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.modeling.platform_prediction import HistoricalPredictor, fit_window
from src.modeling.scenario_prediction import load_scenario_predictor
from src.modeling.split_model_data import REGION_TARGETS


AUDITED_ROWS = """console_key,release_year,na_sales,jp_sales,pal_sales,other_sales
ps4,2017,0.1,0.2,0.3,0.4
x360,2011,0.3,0.2,0.5,0.4
3ds,2016,0.4,0.1,0.2,0.3
ps5,2020,0,0.03,,
ps5,,,0.00,,
ns,2017,,,0.2,
xs,2020,,,,
all,,10,11,12,13
series,,15,16,17,18
,,20,21,22,23
"""


class ScenarioPredictionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        early = cls.make_window(
            range(2008, 2010), (("ps4", "Action", "0.1"), ("x360", "Racing", "2")), (2010, 2012),
        )
        recent = cls.make_window(
            range(2014, 2016), (("ps4", "Action", "0.4"), ("3ds", "Role-Playing", "3")), (2016, 2018),
        )
        cls.historical = HistoricalPredictor((early, recent), (), ())

    @staticmethod
    def make_window(years, platform_genres, evaluation_years):
        training = [
            {"console_key": platform, "genre": genre, "release_year": str(year),
             "publisher": "", "developer": "", **dict.fromkeys(REGION_TARGETS, sales)}
            for platform, genre, sales in platform_genres
            for year in years
            for _ in range(10)
        ]
        evidence = {platform: {region: {"ridge_mae_million": "0.1"} for region in REGION_TARGETS}
                    for platform, _, _ in platform_genres}
        return fit_window(training, "scenario-test", evidence, (2000, years[-1]), evaluation_years)

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.input_dir = Path(directory.name)
        self.audit_path = self.input_dir / "games_audited.csv"
        audit_bytes = AUDITED_ROWS.encode("utf-8")
        self.audit_path.write_bytes(audit_bytes)
        (self.input_dir / "dataset_manifest.json").write_text(json.dumps({
            "dataset_version": "scenario-test",
            "sales_unit": "million copies",
            "artifacts_sha256": {self.audit_path.name: hashlib.sha256(audit_bytes).hexdigest()},
        }), encoding="utf-8")

    def load_predictor(self):
        return load_scenario_predictor(self.historical, self.input_dir)

    def test_lists_audited_platforms_and_excludes_aggregate_and_blank_codes(self):
        predictor = self.load_predictor()

        self.assertEqual(predictor.platforms, ("ps4", "3ds", "x360", "ns", "ps5", "xs"))
        self.assertEqual(predictor.platform_label("ns"), "Switch")
        self.assertEqual(predictor.platform_label("ps5"), "PS5")
        self.assertEqual(predictor.platform_label("x360"), "Xbox 360")
        self.assertEqual(predictor.platform_label("xs"), "Xbox Series X|S")
        for rejected in ("all", "series", "", "unknown"):
            with self.subTest(platform=rejected), self.assertRaisesRegex(ValueError, "audited platform"):
                predictor.estimate(2027, "Action", platform=rejected)

    def test_rejects_an_audited_csv_that_does_not_match_its_manifest(self):
        self.audit_path.write_bytes(self.audit_path.read_bytes() + b"\n")

        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.load_predictor()

    def test_future_same_platform_estimate_only_returns_requested_inputs_and_reference_estimates(self):
        predictor = self.load_predictor()
        result = predictor.estimate(2027, " action ", platform="PS4", publisher=" New Inc ", developer=" Studio ")
        reference = self.historical.predict(2018, "Action", platform="ps4", publisher="New Inc", developer="Studio")

        self.assertEqual(result, {
            "status": "unvalidated_scenario",
            "input": {"console_key": "ps4", "release_year": 2027, "genre": "Action",
                      "publisher": "New Inc", "developer": "Studio"},
            "platform_sales_coverage": dict.fromkeys(REGION_TARGETS, 1),
            "reference": {"console_key": "ps4", "release_year": 2018,
                          "training_release_years_inclusive": [2000, 2015],
                          "evaluated_release_years_inclusive": [2016, 2018]},
            "ridge": reference["ridge"],
            "sales_unit": "million copies",
            "dataset_version": "scenario-test",
        })
        self.assertEqual(predictor.estimate(2040, "Action", platform="PS4", publisher="New Inc",
                                            developer="Studio")["ridge"], reference["ridge"])

    def test_closest_year_uses_the_earlier_window_in_a_tie(self):
        predictor = self.load_predictor()

        self.assertEqual(predictor.genres_for("PS4", 2014), ("Action", "Racing"))
        result = predictor.estimate(2014, "Racing", platform="PS4")
        self.assertEqual(result["reference"]["release_year"], 2012)
        self.assertEqual(result["reference"]["evaluated_release_years_inclusive"], [2010, 2012])
        self.assertEqual(result["ridge"], self.historical.predict(2012, "Racing", platform="PS4")["ridge"])

    def test_year_before_the_first_window_uses_the_earliest_year_for_that_platform(self):
        predictor = self.load_predictor()

        result = predictor.estimate(2001, "Racing", platform="Xbox 360")
        self.assertEqual(result["reference"]["release_year"], 2010)
        self.assertEqual(result["reference"]["console_key"], "x360")

    def test_selecting_genres_and_estimating_both_require_a_calendar_year(self):
        predictor = self.load_predictor()

        for year in (0, 10000, 2027.0, "2027", True):
            with self.subTest(year=year):
                with self.assertRaisesRegex(ValueError, "integer from 1 to 9999"):
                    predictor.genres_for("PS5", year)
                with self.assertRaisesRegex(ValueError, "integer from 1 to 9999"):
                    predictor.estimate(year, "Action", platform="PS5")

        for year in (1, 9999):
            with self.subTest(year=year):
                self.assertIn("Action", predictor.genres_for("PS5", year))
                self.assertEqual(predictor.estimate(year, "Action", platform="PS5")["input"]["release_year"], year)

    def test_platform_without_evaluated_reference_reports_observed_zeros_and_no_estimate(self):
        predictor = self.load_predictor()

        self.assertEqual(predictor.genres_for("PS5", 2027), ("Action", "Role-Playing"))
        result = predictor.estimate(2027, "role-playing", platform="PS5")
        self.assertEqual(result["status"], "insufficient_data")
        self.assertEqual(result["input"]["genre"], "Role-Playing")
        self.assertEqual(result["platform_sales_coverage"], {
            "na_sales": 1, "jp_sales": 2, "pal_sales": 0, "other_sales": 0,
        })
        self.assertIsNone(result["reference"])
        self.assertIsNone(result["ridge"])

    def test_explicit_proxy_uses_its_own_genres_and_year_and_preserves_requested_platform(self):
        predictor = self.load_predictor()

        self.assertEqual(predictor.genres_for("Switch", 2027, reference_platform="Xbox 360"), ("Action", "Racing"))
        result = predictor.estimate(2027, "Racing", platform="Switch", reference_platform="Xbox 360")
        self.assertEqual(result["status"], "unvalidated_scenario")
        self.assertEqual(result["input"]["console_key"], "ns")
        self.assertEqual(result["input"]["release_year"], 2027)
        self.assertEqual(result["reference"]["console_key"], "x360")
        self.assertEqual(result["reference"]["release_year"], 2012)
        self.assertEqual(result["ridge"], self.historical.predict(2012, "Racing", platform="Xbox 360")["ridge"])
        self.assertEqual(result["platform_sales_coverage"], {
            "na_sales": 0, "jp_sales": 0, "pal_sales": 1, "other_sales": 0,
        })
        with self.assertRaisesRegex(ValueError, "evaluated reference platform"):
            predictor.estimate(2027, "Action", platform="Switch", reference_platform="PS5")


if __name__ == "__main__":
    unittest.main()
