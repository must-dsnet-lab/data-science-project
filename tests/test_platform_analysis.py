import unittest

from src.analysis.platform_analysis import filter_records, global_breakdown, global_overview


def release(year, platform="ps4", genre="Action", sales="0", title="game"):
    return {
        "release_year": year, "console_key": platform, "genre": genre,
        "publisher": "", "developer": "", "total_sales": sales, "title_group": title,
    }


class PlatformAnalysisTests(unittest.TestCase):
    def test_filters_inclusive_years_and_preserves_unknown_only_when_requested(self):
        lower = release("2000")
        upper = release("2015")
        unknown = release("")
        rows = [
            release("1999"), lower, upper, release("2016"), unknown,
            release("", platform="ps3"), release("2001", genre="Shooter"),
        ]

        self.assertEqual(filter_records(rows, (2000, 2015), ("ps4",), ("Action",)), [lower, upper])
        self.assertEqual(
            filter_records(rows, (2000, 2015), ("ps4",), ("Action",), include_unknown_year=True),
            [lower, upper, unknown],
        )
        self.assertEqual(filter_records(rows, (2000, 2015), ("PS4",)), [])

    def test_global_overview_distinguishes_zero_sales_from_an_empty_slice(self):
        rows = [release("2000"), release("2001")]
        self.assertEqual(global_overview(rows), {
            "records": 2, "title_groups": 1, "total_sales_million": "0.00",
            "median_sales_million": "0.00", "top_decile_sales_share_pct": "",
        })
        self.assertEqual(global_overview([])["median_sales_million"], "")
        self.assertEqual(global_breakdown([], "genre"), [])

    def test_zero_sales_breakdown_keeps_eligible_and_sparse_counts(self):
        rows = [release("2000")] * 100 + [release("2001", genre="Shooter", title="another")]

        groups = global_breakdown(rows, "genre")
        self.assertEqual([(group["group_status"], group["records"]) for group in groups],
                         [("supported", 100), ("pooled_low_count", 1)])
        self.assertEqual(groups[0]["median_sales_million"], "0.000")
        self.assertTrue(all(group["sales_share_pct"] == "" for group in groups))
        self.assertTrue(all(group["top_decile_sales_share_pct"] == "" for group in groups))

    def test_positive_breakdown_uses_filtered_sales_denominator(self):
        rows = [release("2000", sales="1")] * 100
        rows += [release("2001", genre="Shooter", sales="100", title="another")]

        self.assertEqual(global_overview(rows)["top_decile_sales_share_pct"], "55.00")
        groups = global_breakdown(rows, "genre")
        self.assertEqual([group["sales_share_pct"] for group in groups], ["50.000000", "50.000000"])

    def test_global_overview_retains_half_step_median_before_unit_conversion(self):
        rows = [release("2008", sales="0.12"), release("2008", sales="0.13")]

        self.assertEqual(global_overview(rows)["median_sales_million"], "0.125")
