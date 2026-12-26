import unittest
from decimal import Decimal

from src.analysis.analyze_global_sales import summarize_sales
from src.analysis.analyze_regional_sales import summarize_regions


class SalesSummaryTests(unittest.TestCase):
    def test_top_decile_keeps_zeros_and_splits_a_tie_at_the_cutoff(self):
        # Eleven records leave two above the 90th percentile index.
        sales = [Decimal(value) for value in [5, 3, 0, 3, 1, 1, 1, 1, 1, 1, 3]]
        points, summary = summarize_sales(sales)
        cutoff = next(point for point in points if point["nominal_percentile"] == 90)

        self.assertEqual(summary["zero_sales_records"], 1)
        self.assertEqual(cutoff["cumulative_records"], 9)
        self.assertEqual(cutoff["cumulative_sales_million"], "12.00")
        self.assertEqual(summary["top_decile_records"], 2)
        self.assertEqual(summary["top_decile_sales_million"], "8.00")
        self.assertEqual(summary["top_decile_sales_share_pct"], "40.00")

    def test_regional_weights_use_only_comparable_rows_but_coverage_counts_all(self):
        records = [
            dict(regional_status="comparable", total_sales="1.01",
                 na_sales="1", jp_sales="0", pal_sales="0", other_sales="0"),
            dict(regional_status="comparable", total_sales="3",
                 na_sales="0", jp_sales="1", pal_sales="1", other_sales="1"),
            dict(regional_status="missing_or_invalid_sales", total_sales="9",
                 na_sales="9", jp_sales="", pal_sales="", other_sales=""),
        ]
        rows = summarize_regions(records, "all_platforms")
        north_america = next(row for row in rows if row["region"] == "North America")

        self.assertEqual(north_america["coverage_pct"], "66.666667")
        self.assertEqual(north_america["four_region_sales_million"], "4.00")
        # North America accounts for one of two records and one of four million copies.
        self.assertEqual(north_america["equal_record_share_pct"], "50.000000")
        self.assertEqual(north_america["pooled_sales_share_pct"], "25.000000")
