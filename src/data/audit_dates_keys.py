"""Audit Raw date fields, exact duplicates, and normalized title/platform keys."""

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.compare_sources import RAW_CSV, read_snapshot

DATE_COLUMNS = ["release_date", "last_update"]
KEY_COLUMNS = ["title_group", "console_key"]
EXAMPLE_COLUMNS = ["title", "console", "release_date", "total_sales"]


def parse_dates(values: pd.Series) -> pd.Series:
    text = values.str.strip()
    format_matches = text.str.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", na=False)
    return pd.to_datetime(text.where(format_matches), format="%d-%m-%Y", errors="coerce")


def normalize_key(values: pd.Series) -> pd.Series:
    key = values.str.normalize("NFC").str.strip().str.replace(r"\s+", " ", regex=True).str.casefold()
    return key.mask(key.eq(""))


def build_record_keys(raw: pd.DataFrame) -> pd.DataFrame:
    keys = pd.DataFrame(
        {
            "title_group": normalize_key(raw["title"]),
            "console_key": normalize_key(raw["console"]),
            "exact_duplicate": raw.duplicated(keep="first"),
        }
    )
    usable = keys[KEY_COLUMNS].notna().all(axis=1) & ~keys["exact_duplicate"]
    comparable = keys.loc[usable, KEY_COLUMNS]
    candidate_records = comparable.index[comparable.duplicated(keep=False)]
    keys["title_console_conflict"] = keys.index.isin(candidate_records)
    return keys


def audit_date_column(values: pd.Series) -> dict:
    dates = parse_dates(values)
    blank = values.str.strip().eq("")
    invalid = dates.isna() & ~blank
    valid_dates = dates.dropna()
    return {
        "blank": int(blank.sum()),
        "invalid_nonblank": int(invalid.sum()),
        "valid": len(valid_dates),
        "earliest": valid_dates.min().date().isoformat() if len(valid_dates) else None,
        "latest": valid_dates.max().date().isoformat() if len(valid_dates) else None,
        "invalid_raw_data_records": [int(index) + 1 for index in invalid.index[invalid][:3]],
    }


def raw_examples(raw: pd.DataFrame, indices: pd.Index) -> list[dict]:
    sample = raw.loc[indices, EXAMPLE_COLUMNS].copy()
    sample.insert(0, "raw_data_record", sample.index + 1)
    return sample.to_dict(orient="records")


def audit_record_keys(raw: pd.DataFrame) -> dict:
    keys = build_record_keys(raw)
    missing_key = keys[KEY_COLUMNS].isna().any(axis=1)
    comparable = keys.loc[~missing_key & ~keys["exact_duplicate"], KEY_COLUMNS]
    candidates = keys.loc[keys["title_console_conflict"], KEY_COLUMNS]
    platform_counts = comparable.groupby("title_group", sort=False)["console_key"].nunique()
    cross_platform = platform_counts.index[platform_counts.gt(1)]
    cross_records = comparable.loc[comparable["title_group"].isin(cross_platform)]

    cross_example = cross_records.head(0)
    if not cross_records.empty:
        first_title = cross_records.iloc[0]["title_group"]
        cross_example = cross_records.loc[cross_records["title_group"].eq(first_title)]
        cross_example = cross_example.drop_duplicates("console_key").head(2)

    candidate_example = candidates.head(0)
    if not candidates.empty:
        first_pair = candidates.iloc[0]
        candidate_example = candidates.loc[candidates.eq(first_pair).all(axis=1)].head(2)

    return {
        "exact_duplicate_copies": int(keys["exact_duplicate"].sum()),
        "records_with_missing_title_or_platform_key": int(missing_key.sum()),
        "distinct_title_groups": keys["title_group"].nunique(),
        "cross_platform_title_groups": len(cross_platform),
        "cross_platform_records": len(cross_records),
        "title_platform_candidate_groups": len(candidates.drop_duplicates()),
        "title_platform_candidate_records": len(candidates),
        "cross_platform_example": raw_examples(raw, cross_example.index),
        "same_platform_candidate_example": raw_examples(raw, candidate_example.index),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW_CSV)
    args = parser.parse_args()
    try:
        raw, raw_info = read_snapshot(args.raw)
        report = {
            "raw": raw_info,
            "date_columns": {field: audit_date_column(raw[field]) for field in DATE_COLUMNS},
            "record_keys": audit_record_keys(raw),
        }
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Date and key audit failed: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
