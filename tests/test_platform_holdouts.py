import unittest

from src.modeling.evaluate_platform_holdouts import evaluate_platforms
from src.modeling.split_model_data import REGION_TARGETS


def release(platform, record_id, sales, year, **overrides):
    return {
        "console_key": platform, "record_id": record_id, "release_year": year,
        "genre": "Action", "publisher": "", "developer": "",
        **dict.fromkeys(REGION_TARGETS, sales), **overrides,
    }


class PlatformHoldoutTests(unittest.TestCase):
    def test_threshold_requires_every_target_and_reports_the_failed_targets(self):
        training = [
            release(platform, f"train-{platform}-{index}", "1", "2015")
            for platform in ("supported", "sparse") for index in range(10)
        ]
        training[-1]["jp_sales"] = ""
        holdout = [
            release(platform, f"test-{platform}-{index}", "3", "2017")
            for platform in ("supported", "sparse") for index in range(30)
        ]
        holdout[-1]["other_sales"] = ""

        report = evaluate_platforms(training, holdout)

        self.assertEqual(report["supported_platforms"], ["supported"])
        self.assertEqual(report["platform_counts"]["ineligible"], 1)
        sparse = report["platforms"]["sparse"]
        self.assertEqual(sparse["insufficient_training_targets"], ["jp_sales"])
        self.assertEqual(sparse["insufficient_holdout_targets"], ["other_sales"])
        self.assertEqual(sparse["regional_metrics"]["jp_sales"]["train_records"], 9)
        self.assertEqual(sparse["regional_metrics"]["other_sales"]["test_records"], 29)
        self.assertNotIn("ridge", sparse["regional_metrics"]["jp_sales"])

    def test_scoring_keeps_observed_zero_and_uses_all_platforms_for_the_baseline(self):
        training = [release("supported", f"train-a-{index}", "1", "2015") for index in range(10)]
        training += [release("training-only", f"train-b-{index}", "2", "2015") for index in range(11)]
        holdout = [release("supported", f"test-a-{index}", "3", "2017") for index in range(30)]
        holdout.append(release("supported", "test-zero", "0", "2017", jp_sales="", pal_sales="", other_sales=""))

        report = evaluate_platforms(training, holdout)
        metrics = report["platforms"]["supported"]["regional_metrics"]

        self.assertEqual(metrics["na_sales"]["test_records"], 31)
        self.assertEqual(metrics["jp_sales"]["test_records"], 30)
        self.assertEqual(metrics["na_sales"]["median_baseline"]["mae_million"], "1.032258")
        self.assertEqual(metrics["jp_sales"]["median_baseline"]["mae_million"], "1.000000")
        self.assertEqual(metrics["jp_sales"]["ridge"]["r2"], None)
