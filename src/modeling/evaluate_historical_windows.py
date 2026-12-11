"""Evaluate earlier release windows on unseen titles across platforms."""

import argparse
from decimal import InvalidOperation
from pathlib import Path

import numpy as np

from src.modeling.evaluate_platform_holdouts import evaluate_platforms
from src.data.sample_data import (
    INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord, load_main_records,
    record_ids_sha256, write_json_report,
)
from src.modeling.train_sales_regression import (
    CATEGORY_FIELDS, MIN_CATEGORY_COUNT, RIDGE_PENALTY, SALES_SCALE_MILLION,
)

HISTORICAL_WINDOWS = ((2010, 2012), (2013, 2015))
OUTPUT = ROOT / "reports" / "r20_historical_windows" / "historical_windows.json"


def split_historical_window(
    records: list[GameRecord], years: tuple[int, int]
) -> dict[str, list[GameRecord]]:
    start, end = years
    training = []
    candidates = []
    record_ids = set()
    for row in records:
        record_id = row["record_id"]
        if not record_id or record_id in record_ids:
            raise ValueError(f"Missing or duplicate record ID: {record_id!r}.")
        if not row["title_group"]:
            raise ValueError(f"Missing title group for {record_id}.")
        record_ids.add(record_id)

        release_year = int(row["release_year"])
        if TRAIN_YEARS[0] <= release_year < start:
            training.append(row)
        elif start <= release_year <= end:
            candidates.append(row)

    training_titles = {row["title_group"] for row in training}
    holdout = []
    excluded = []
    for row in candidates:
        if row["title_group"] in training_titles:
            excluded.append(row)
        else:
            holdout.append(row)
    return {"train": training, "test": holdout, "excluded_seen_titles": excluded}


def window_metadata(splits: dict[str, list[GameRecord]], years: tuple[int, int]) -> dict:
    training = splits["train"]
    holdout = splits["test"]
    excluded = splits["excluded_seen_titles"]
    training_titles = {row["title_group"] for row in training}
    holdout_titles = {row["title_group"] for row in holdout}
    return {
        "training_release_years_inclusive": [TRAIN_YEARS[0], years[0] - 1],
        "evaluated_release_years_inclusive": list(years),
        "training_records": len(training),
        "holdout_records": len(holdout),
        "excluded_seen_title_records": len(excluded),
        "training_record_ids_sha256": record_ids_sha256(training),
        "holdout_record_ids_sha256": record_ids_sha256(holdout),
        "excluded_seen_title_record_ids_sha256": record_ids_sha256(excluded),
        "train_holdout_title_overlap": len(training_titles & holdout_titles),
    }


def model_settings() -> dict:
    return {
        "fit_scope": "all_platforms",
        "feature_fields": [*CATEGORY_FIELDS, "release_year"],
        "min_category_count": MIN_CATEGORY_COUNT,
        "ridge_penalty": RIDGE_PENALTY,
        "target_log1p_scale_million": SALES_SCALE_MILLION,
        "sales_unit": "million copies",
    }


def evaluate_historical_windows(records: list[GameRecord], manifest: dict) -> dict:
    windows = {}
    for years in HISTORICAL_WINDOWS:
        splits = split_historical_window(records, years)
        windows[f"{years[0]}-{years[1]}"] = {
            **window_metadata(splits, years),
            **evaluate_platforms(splits["train"], splits["test"]),
        }
    return {
        "dataset_version": manifest["dataset_version"],
        "input_sha256": manifest["artifacts_sha256"]["games_main.csv"],
        **model_settings(),
        "title_policy": "Exclude evaluation records whose title_group occurs in training on any platform.",
        "windows": windows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        records, manifest = load_main_records(args.input_dir)
        report = evaluate_historical_windows(records, manifest)
        write_json_report(args.output, report)
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Historical window evaluation failed: {error}\n")

    for window, evidence in report["windows"].items():
        supported = ", ".join(evidence["supported_platforms"]) or "none"
        print(f"{window} eligible platforms: {supported}")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
