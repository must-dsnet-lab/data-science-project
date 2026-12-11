"""Validate one model per regional sales target in the R09 training window."""

import argparse
from decimal import InvalidOperation
from pathlib import Path

import numpy as np

from src.data.sample_data import INPUT_DIR, ROOT, TRAIN_YEARS, load_main_records, record_ids_sha256, write_json_report
from src.modeling.split_model_data import REGION_TARGETS, split_model_records
from src.modeling.train_sales_regression import (
    CATEGORY_FIELDS, EXAMPLE_PS4, MIN_CATEGORY_COUNT, RIDGE_PENALTY, SALES_SCALE_MILLION,
    summarize_regression,
)

OUTPUT = ROOT / "reports" / "r12_regional_models" / "regional_validation.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        rows, manifest = load_main_records(args.input_dir)
        training = split_model_records(rows)["train"]
        regions = {}
        example_sales = {}
        for target in REGION_TARGETS:
            summary = summarize_regression(training, target, include_ps4=True)
            example = summary.pop("illustrative_training_window_prediction")
            example_sales[target] = example["predicted_sales_million"]
            regions[target] = summary

        write_json_report(args.output, {
            "dataset_version": manifest["dataset_version"],
            "games_main_sha256": manifest["artifacts_sha256"]["games_main.csv"],
            "training_record_ids_sha256": record_ids_sha256(training),
            "training_release_years_inclusive": list(TRAIN_YEARS),
            "fit_scope": "all_platforms",
            "validation_group": "title_group",
            "sales_unit": "million copies",
            "feature_fields": [*CATEGORY_FIELDS, "release_year"],
            "min_category_count": MIN_CATEGORY_COUNT,
            "ridge_penalty": RIDGE_PENALTY,
            "target_log1p_scale_million": SALES_SCALE_MILLION,
            "regions": regions,
            "illustrative_ps4_prediction": {"input": EXAMPLE_PS4, "ridge_sales_million": example_sales},
        })
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Regional model validation failed: {error}\n")

    print("Target       Labels    Median MAE     Ridge MAE   PS4 rows  PS4 median MAE   PS4 ridge MAE")
    for target, region in regions.items():
        ps4 = region["ps4_validation"]
        median_mae = ps4["median_mae_million"] or "n/a"
        ridge_mae = ps4["ridge_mae_million"] or "n/a"
        print(f"{target:<12} {region['observed_target_records']:>6,} "
              f"{region['median_validation_mae_million']:>13} {region['ridge_validation_mae_million']:>13} "
              f"{ps4['records']:>10} {median_mae:>15} {ridge_mae:>15}")
    print("MAE in million copies. Training-window validation only.")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
