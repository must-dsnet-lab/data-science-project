import unittest

from src.analysis.audit_sales_coverage import coverage_counts, sales_band


class SalesCoverageTests(unittest.TestCase):
    def test_keeps_observed_zero_and_counts_four_region_coverage_over_the_main_sample(self):
        empty = {"na_sales": "", "jp_sales": "", "pal_sales": "", "other_sales": ""}
        rows = [
            {**empty, "total_sales": "", "main_exclusion": "missing_or_invalid_total_sales", "regional_status": "missing_or_invalid_sales"},
            {**empty, "total_sales": "0.0", "main_exclusion": "included", "regional_status": "nonpositive_total", "jp_sales": "0.0"},
            {**empty, "total_sales": "1.0", "main_exclusion": "included", "regional_status": "comparable", "jp_sales": "0.20"},
        ]

        result = coverage_counts(rows)

        self.assertEqual(result["raw_records"], 3)
        self.assertEqual(result["observed_total_records"], 2)
        self.assertEqual(result["main_records"], 2)
        self.assertEqual(result["jp_sales_observed_in_main"], 2)
        self.assertEqual(result["comparable_main_records"], 1)
        self.assertEqual(result["comparable_pct_of_main"], "50.000000")

    def test_sales_bands_include_zero_and_close_at_the_specified_boundaries(self):
        self.assertEqual([sales_band(value) for value in ["0.0", "0.09", "0.1", "0.99", "1.0"]], [
            "Zero", "Above 0 to below 0.1", "0.1 to below 1", "0.1 to below 1", "1 or more",
        ])
