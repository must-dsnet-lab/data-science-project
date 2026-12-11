"""Validate a North American sales median baseline within the training period."""

import argparse
import hashlib
from decimal import Decimal, InvalidOperation
from itertools import chain
from pathlib import Path
from statistics import median

from src.data.sample_data import (
    INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord, load_main_records,
    observed_target_records, record_ids_sha256, write_json_report,
)
from src.modeling.split_model_data import split_model_records

TARGET = "na_sales"
FOLD_COUNT = 5
OUTPUT = ROOT / "reports" / "r10_median_baseline" / "na_median_baseline.json"


def grouped_validation_folds(records: list[GameRecord]) -> list[list[GameRecord]]:
    folds = [[] for _ in range(FOLD_COUNT)]
    for row in records:
        digest = hashlib.sha256(row["title_group"].encode("utf-8")).digest()
        index = int.from_bytes(digest, "big") % FOLD_COUNT
        folds[index].append(row)

    if any(not fold for fold in folds):
        raise ValueError("Each validation fold requires at least one observed target.")
    return folds


def summarize_baseline(training: list[GameRecord], target: str = TARGET) -> dict:
    observed = observed_target_records(training, target)
    folds = grouped_validation_folds(observed)
    fold_sales = [[Decimal(row[target]) for row in fold] for fold in folds]
    all_sales = list(chain.from_iterable(fold_sales))

    fold_results = []
    total_absolute_error = Decimal(0)
    for index, (fold, validation_sales) in enumerate(zip(folds, fold_sales)):
        fit_sales = list(chain.from_iterable(fold_sales[:index] + fold_sales[index + 1:]))
        prediction = median(fit_sales)
        absolute_error = sum(abs(actual - prediction) for actual in validation_sales)
        total_absolute_error += absolute_error
        fold_results.append({
            "fold": index + 1,
            "fit_records": len(fit_sales),
            "validation_records": len(fold),
            "validation_title_groups": len({row["title_group"] for row in fold}),
            "validation_record_ids_sha256": record_ids_sha256(fold),
            "median_million": f"{prediction:.6f}",
            "mae_million": f"{absolute_error / len(fold):.6f}",
        })

    return {
        "training_records": len(training),
        "observed_target_records": len(observed),
        "observed_title_groups": len({row["title_group"] for row in observed}),
        "missing_target_records": len(training) - len(observed),
        "zero_target_records": all_sales.count(Decimal(0)),
        "full_training_median_million": f"{median(all_sales):.6f}",
        "validation_mae_million": f"{total_absolute_error / len(observed):.6f}",
        "folds": fold_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        rows, manifest = load_main_records(args.input_dir)
        training = split_model_records(rows)["train"]
        summary = summarize_baseline(training)
        report = {
            "dataset_version": manifest["dataset_version"],
            "games_main_sha256": manifest["artifacts_sha256"]["games_main.csv"],
            "training_record_ids_sha256": record_ids_sha256(training),
            "training_release_years_inclusive": list(TRAIN_YEARS),
            "target": TARGET,
            "scope": "all_platforms",
            "sales_unit": "million copies",
            "validation_group": "title_group",
            "fold_assignment": "Big-endian SHA-256 of UTF-8 title_group modulo 5, with report folds numbered 1–5.",
            **summary,
        }
        write_json_report(args.output, report)
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Median baseline failed: {error}\n")

    print(f"Observed NA training labels: {summary['observed_target_records']:,}")
    print(f"Full-training median: {summary['full_training_median_million']} million copies")
    print(f"Grouped validation MAE: {summary['validation_mae_million']} million copies")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
