import hashlib
import unittest

from src.modeling.evaluate_historical_windows import (
    evaluate_historical_windows, split_historical_window, window_metadata,
)
from src.modeling.split_model_data import REGION_TARGETS


def release(record_id, year, title, platform="ps3", sales="1"):
    return {
        "record_id": record_id,
        "release_year": str(year),
        "title_group": title,
        "console_key": platform,
        "genre": "Action",
        "publisher": "",
        "developer": "",
        **dict.fromkeys(REGION_TARGETS, sales),
    }


class HistoricalWindowTests(unittest.TestCase):
    def test_window_excludes_training_titles_across_platforms(self):
        start = release("b-start", 2010, "new title")
        end = release("a-end", 2012, "new title", "x360")
        train = release("past", 2009, "returning title", "ps2")
        returning = release("seen", 2011, "returning title", "ps3")
        first_year = release("first", 2000, "first title")
        future = release("future", 2013, "new title")
        years = (2010, 2012)

        split = split_historical_window([start, future, train, first_year, returning, end], years)

        self.assertEqual(split["train"], [train, first_year])
        self.assertEqual(split["test"], [start, end])
        self.assertEqual(split["excluded_seen_titles"], [returning])

        self.assertEqual(window_metadata(split, years), {
            "training_release_years_inclusive": [2000, 2009],
            "evaluated_release_years_inclusive": [2010, 2012],
            "training_records": 2,
            "holdout_records": 2,
            "excluded_seen_title_records": 1,
            "training_record_ids_sha256": hashlib.sha256(b"first\npast\n").hexdigest(),
            "holdout_record_ids_sha256": hashlib.sha256(b"a-end\nb-start\n").hexdigest(),
            "excluded_seen_title_record_ids_sha256": hashlib.sha256(b"seen\n").hexdigest(),
            "train_holdout_title_overlap": 0,
        })

    def test_refits_each_window_and_applies_the_four_region_thresholds_after_exclusion(self):
        records = [
            release(f"{platform}-train-{i}", 2009, f"{platform}-train-{i}", platform)
            for platform in ("ps3", "x360")
            for i in range(10)
        ]
        records += [release(f"ps3-early-{i}", 2010, f"ps3-early-{i}", sales="3") for i in range(30)]
        records += [release(f"ps3-late-{i}", 2013, f"ps3-late-{i}", sales="3") for i in range(30)]
        records += [
            release(f"x360-holdout-{i}", 2012, f"x360-holdout-{i}", "x360", sales="3")
            for i in range(29)
        ]
        records.append(release("x360-reissue", 2012, "ps3-train-0", "x360", sales="3"))
        manifest = {"dataset_version": "test", "artifacts_sha256": {"games_main.csv": "input-hash"}}

        report = evaluate_historical_windows(records, manifest)

        self.assertEqual(report["dataset_version"], "test")
        self.assertEqual(report["input_sha256"], "input-hash")
        self.assertEqual(report["fit_scope"], "all_platforms")
        first, second = (report["windows"][key] for key in ("2010-2012", "2013-2015"))
        self.assertEqual(first["supported_platforms"], ["ps3"])
        self.assertEqual(second["supported_platforms"], ["ps3"])
        self.assertEqual(first["platforms"]["x360"]["insufficient_holdout_targets"], list(REGION_TARGETS))
        self.assertEqual(first["platforms"]["x360"]["test_records"], 29)
        self.assertEqual(second["training_release_years_inclusive"], [2000, 2012])
        self.assertEqual(second["training_records"], 80)
        for window, training_count, baseline_mae in (
            (first, 10, "2.000000"), (second, 40, "0.000000")
        ):
            metrics = window["platforms"]["ps3"]["regional_metrics"]
            self.assertEqual(set(metrics), set(REGION_TARGETS))
            for region in metrics.values():
                self.assertEqual(region["train_records"], training_count)
                self.assertEqual(region["test_records"], 30)
                self.assertIn("mae_million", region["ridge"])
                self.assertEqual(region["median_baseline"]["mae_million"], baseline_mae)

    def test_rejects_duplicate_ids_in_the_input(self):
        with self.assertRaisesRegex(ValueError, "duplicate record ID"):
            split_historical_window([
                release("duplicate", 2009, "past title"),
                release("duplicate", 2012, "new title"),
            ], (2010, 2012))
