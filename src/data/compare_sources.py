"""Record file fingerprints and compare the Raw and Cleaned sales snapshots."""

import argparse
import hashlib
import io
import json
from pathlib import Path

import pandas as pd

from src.paths import ROOT

RAW_CSV = ROOT / "data" / "raw" / "Video Games Sales (1980-2024) - Raw.csv"
TEXT_FIELDS = ["title", "console", "genre", "publisher", "developer"]


def read_snapshot(path: Path):
    content = path.read_bytes()
    records = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return records, {
        "file": path.name,
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "rows": len(records),
        "columns": len(records.columns),
    }


def select_reference_records(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep the original order and index of records represented in Cleaned."""
    return raw.loc[raw["release_date"].ne("") & raw["total_sales"].ne("")]


def compare_records(raw: pd.DataFrame, cleaned: pd.DataFrame) -> dict:
    shared_required = {*TEXT_FIELDS, "total_sales", "critic_score"}
    for name, table, date_field in (("Raw", raw, "release_date"), ("Cleaned", cleaned, "release_year")):
        missing = sorted((shared_required | {date_field}).difference(table.columns))
        if missing:
            raise ValueError(f"{name} is missing columns: {', '.join(missing)}")

    eligible = select_reference_records(raw)
    if eligible.empty or len(eligible) != len(cleaned):
        raise ValueError(f"Cannot align {len(eligible):,} eligible Raw records with {len(cleaned):,} Cleaned records.")

    source_records = eligible.index + 1
    eligible = eligible.reset_index(drop=True)
    expected = eligible[TEXT_FIELDS].copy()
    expected["developer"] = expected["developer"].replace("", "Unknown")
    expected["total_sales"] = pd.to_numeric(eligible["total_sales"])
    expected["release_year"] = pd.to_datetime(eligible["release_date"], format="%d-%m-%Y").dt.year

    observed = cleaned[TEXT_FIELDS].copy()
    observed["total_sales"] = pd.to_numeric(cleaned["total_sales"])
    observed["release_year"] = pd.to_numeric(cleaned["release_year"])

    differences = expected.ne(observed)
    mismatches = differences.any(axis=1)
    if mismatches.any():
        position = mismatches.idxmax()
        fields = ", ".join(differences.columns[differences.loc[position]])
        raise ValueError(
            f"Raw record {source_records[position]:,} and Cleaned record {position + 1:,} differ in: {fields}."
        )

    repeated_profiles = expected.loc[expected.duplicated(keep=False)].drop_duplicates()
    first = eligible.iloc[0]
    return {
        "aligned_records": len(eligible),
        "compared_fields": expected.columns.tolist(),
        "non_unique_compared_profiles": len(repeated_profiles),
        "blank_developers_replaced_with_unknown": int(eligible["developer"].eq("").sum()),
        "example": {
            "raw_data_record": int(source_records[0]),
            "cleaned_data_record": 1,
            "title": first["title"],
            "console": first["console"],
            "raw_release_date": first["release_date"],
            "cleaned_release_year": int(observed.iloc[0]["release_year"]),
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
        comparison = compare_records(raw, cleaned)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Source comparison failed: {error}\n")

    report = {
        "raw": raw_info,
        "cleaned_reference": cleaned_info,
        "shared_columns": raw.columns.intersection(cleaned.columns).tolist(),
        "raw_only_columns": raw.columns.difference(cleaned.columns, sort=False).tolist(),
        "cleaned_only_columns": cleaned.columns.difference(raw.columns, sort=False).tolist(),
        "record_comparison": comparison,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
