"""Count empty fields and observed zeros, and trace Cleaned score fills."""

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.compare_sources import RAW_CSV, compare_records, read_snapshot, select_reference_records

SALES_FIELDS = ["total_sales", "na_sales", "jp_sales", "pal_sales", "other_sales"]


def numeric_values(cells: pd.Series) -> pd.Series:
    stripped = cells.str.strip()
    return pd.to_numeric(stripped.mask(stripped.eq("")))


def first_raw_record(mask: pd.Series) -> int | None:
    matches = mask.index[mask.fillna(False)]
    return int(matches[0]) + 1 if len(matches) else None


def audit_sales(raw: pd.DataFrame) -> dict:
    missing_by_column = {column: int(raw[column].str.strip().eq("").sum()) for column in raw}
    sales = raw[SALES_FIELDS].apply(numeric_values)
    sales_counts = {}
    for field in SALES_FIELDS:
        values = sales[field]
        sales_counts[field] = {
            "missing": int(values.isna().sum()),
            "observed": int(values.notna().sum()),
            "zero": int(values.eq(0).sum()),
        }
    total = sales["total_sales"]
    return {
        "missing_by_column": missing_by_column,
        "sales": sales_counts,
        "example_raw_records": {
            "missing_total_sales": first_raw_record(total.isna()),
            "zero_total_sales": first_raw_record(total.eq(0)),
        },
    }


def audit_scores(raw: pd.DataFrame, cleaned: pd.DataFrame) -> dict:
    alignment = compare_records(raw, cleaned)
    paired_raw = select_reference_records(raw)
    raw_scores = numeric_values(paired_raw["critic_score"])
    cleaned_scores = numeric_values(cleaned["critic_score"])
    cleaned_scores.index = raw_scores.index

    raw_missing = raw_scores.isna()
    raw_observed = raw_scores.notna()
    raw_7_3 = raw_scores.eq(7.3).fillna(False)
    cleaned_7_3 = cleaned_scores.eq(7.3).fillna(False)
    filled = raw_missing & cleaned_scores.notna()
    filled_7_3 = raw_missing & cleaned_7_3
    retained_7_3 = raw_7_3 & cleaned_7_3
    observed_changed = raw_observed & (cleaned_scores.isna() | raw_scores.ne(cleaned_scores))

    return {
        "aligned_records": alignment["aligned_records"],
        "raw_observed": int(raw_observed.sum()),
        "raw_missing": int(raw_missing.sum()),
        "raw_observed_median": float(raw_scores.median()) if raw_observed.any() else None,
        "raw_missing_becomes_7_3": int(filled_7_3.sum()),
        "raw_missing_filled_with_other_value": int((filled & ~cleaned_7_3).sum()),
        "raw_7_3_retained": int(retained_7_3.sum()),
        "cleaned_7_3": int(cleaned_7_3.sum()),
        "observed_raw_scores_changed_or_removed": int(observed_changed.sum()),
        "example_raw_records": {
            "missing_score_becomes_7_3": first_raw_record(filled_7_3),
            "observed_7_3_retained": first_raw_record(retained_7_3),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW_CSV)
    parser.add_argument("--cleaned-reference", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw, raw_info = read_snapshot(args.raw)
        cleaned, cleaned_info = read_snapshot(args.cleaned_reference)
        score_audit = audit_scores(raw, cleaned)
        raw_audit = audit_sales(raw)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Missing value audit failed: {error}\n")

    report = {
        "raw": raw_info,
        "cleaned_reference": cleaned_info,
        "raw_audit": raw_audit,
        "paired_score_audit": score_audit,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
