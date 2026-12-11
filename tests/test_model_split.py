import unittest

from src.modeling.split_model_data import split_model_records, summarize_coverage


def release(record_id, year, title, console="ps4", japan_sales=""):
    return {
        "record_id": record_id,
        "release_year": str(year),
        "title_group": title,
        "console_key": console,
        "na_sales": "",
        "jp_sales": japan_sales,
        "pal_sales": "",
        "other_sales": "",
        "regional_status": "missing_or_invalid_sales",
    }


class ModelSplitTests(unittest.TestCase):
    def test_preserves_early_rows_and_excludes_later_editions_of_seen_titles(self):
        early = release("early", 2000, "first game")
        seen = release("seen", 2015, "returning game", "x360")
        seen_later = release("seen-later", 2016, "returning game")
        new_ps4 = release("new-ps4", 2016, "new game")
        new_xone = release("new-xone", 2018, "new game", "xone")

        split = split_model_records([seen_later, early, new_ps4, seen, new_xone])

        self.assertEqual(split["train"], [early, seen])
        self.assertEqual(split["test"], [new_ps4, new_xone])
        self.assertEqual(split["excluded_seen_titles"], [seen_later])

    def test_keeps_observed_japan_zero_without_requiring_the_other_regions(self):
        rows = [
            release("observed", 2016, "new game", japan_sales="0.12"),
            release("another-edition", 2017, "new game", japan_sales="0.04"),
            release("observed-zero", 2017, "other game", japan_sales="0.0"),
            release("missing", 2018, "game with no label"),
        ]

        coverage = summarize_coverage(rows)

        self.assertEqual(coverage["regions"]["jp_sales"], {
            "observed_records": 3, "observed_title_groups": 2,
            "missing_records": 1, "zero_records": 1,
        })
        self.assertEqual(coverage["four_region_comparable"], {"records": 0, "title_groups": 0})

    def test_rejects_release_years_outside_the_main_window(self):
        with self.assertRaises(ValueError):
            split_model_records([release("too-late", 2019, "future game")])

    def test_rejects_duplicate_record_ids(self):
        with self.assertRaises(ValueError):
            split_model_records([
                release("same-id", 2015, "early game"),
                release("same-id", 2018, "late game"),
            ])
