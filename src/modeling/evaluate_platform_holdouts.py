"""Evaluate the frozen regional models on supported unseen-title platforms."""

import argparse
from collections import defaultdict
from decimal import InvalidOperation
from pathlib import Path

import numpy as np

from src.modeling.evaluate_ps4_holdout import error_metrics, verify_frozen_plan
from src.data.sample_data import (
    INPUT_DIR, ROOT, GameRecord, load_main_records, observed_target_records,
    record_ids_sha256, write_json_report,
)
from src.modeling.split_model_data import REGION_TARGETS, split_model_records
from src.modeling.train_sales_regression import MIN_CATEGORY_COUNT, fit_ridge

OUTPUT = ROOT / "reports" / "r19_platform_holdout" / "platform_holdout_evaluation.json"
MIN_HOLDOUT_LABELS = 30


def group_by_platform(records: list[GameRecord]) -> dict[str, list[GameRecord]]:
    groups = defaultdict(list)
    for row in records:
        groups[row["console_key"]].append(row)
    return groups


def evaluate_platforms(training: list[GameRecord], holdout: list[GameRecord]) -> dict:
    training_by_platform = group_by_platform(training)
    holdout_by_platform = group_by_platform(holdout)
    platform_keys = sorted(training_by_platform.keys() | holdout_by_platform.keys())
    platforms = {}
    supported_platforms = []
    holdout_targets = {}

    # Determine eligibility from label counts before fitting or comparing errors.
    for key in platform_keys:
        train_rows = training_by_platform.get(key, [])
        test_rows = holdout_by_platform.get(key, [])
        train_counts = {
            target: len(observed_target_records(train_rows, target)) for target in REGION_TARGETS
        }
        test_targets = {
            target: observed_target_records(test_rows, target) for target in REGION_TARGETS
        }
        insufficient_training = [
            target for target in REGION_TARGETS if train_counts[target] < MIN_CATEGORY_COUNT
        ]
        insufficient_holdout = [
            target for target in REGION_TARGETS if len(test_targets[target]) < MIN_HOLDOUT_LABELS
        ]
        eligible = not (insufficient_training or insufficient_holdout)
        platforms[key] = {
            "eligible": eligible,
            "train_records": len(train_rows),
            "test_records": len(test_rows),
            "insufficient_training_targets": insufficient_training,
            "insufficient_holdout_targets": insufficient_holdout,
            "regional_metrics": {
                target: {
                    "train_records": train_counts[target],
                    "test_records": len(test_targets[target]),
                    "test_record_ids_sha256": record_ids_sha256(test_targets[target]),
                }
                for target in REGION_TARGETS
            },
        }
        if eligible:
            supported_platforms.append(key)
            holdout_targets[key] = test_targets

    if supported_platforms:
        for target in REGION_TARGETS:
            fitting = observed_target_records(training, target)
            fit_sales = np.array([float(row[target]) for row in fitting])
            median = float(np.median(fit_sales))
            ridge = fit_ridge(fitting, fit_sales)
            for key in supported_platforms:
                observed = holdout_targets[key][target]
                actual = np.array([float(row[target]) for row in observed])
                platforms[key]["regional_metrics"][target].update({
                    "median_baseline": error_metrics(actual, np.full(actual.shape, median)),
                    "ridge": error_metrics(actual, ridge.predict(observed)),
                })

    return {
        "eligibility": {
            "minimum_training_labels_per_target": MIN_CATEGORY_COUNT,
            "minimum_holdout_labels_per_target": MIN_HOLDOUT_LABELS,
        },
        "platform_counts": {
            "total": len(platforms),
            "eligible": len(supported_platforms),
            "ineligible": len(platforms) - len(supported_platforms),
            "insufficient_training": sum(bool(platform["insufficient_training_targets"])
                                         for platform in platforms.values()),
            "insufficient_holdout": sum(bool(platform["insufficient_holdout_targets"])
                                        for platform in platforms.values()),
        },
        "supported_platforms": supported_platforms,
        "platforms": platforms,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        records, manifest = load_main_records(args.input_dir)
        splits = split_model_records(records)
        frozen = verify_frozen_plan(splits, manifest)
        report = evaluate_platforms(splits["train"], splits["test"])
        write_json_report(args.output, {**frozen, "sales_unit": "million copies", **report})
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Platform holdout evaluation failed: {error}\n")

    supported = ", ".join(report["supported_platforms"]) or "none"
    print(f"Eligible platforms: {supported}")
    print(f"Platform counts: {report['platform_counts']['eligible']} eligible, "
          f"{report['platform_counts']['ineligible']} ineligible")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
