"""Evaluate the fixed regional sales models on R09's unseen PS4 titles."""

import argparse
import json
from collections import Counter
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

import numpy as np

from src.data.sample_data import (
    INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord, load_main_records,
    observed_target_records, record_ids_sha256, write_json_report,
)
from src.modeling.split_model_data import OUTPUT as R09_REPORT
from src.modeling.split_model_data import REGION_TARGETS, TEST_YEARS, count_records_and_titles, split_model_records
from src.modeling.train_regional_models import OUTPUT as R12_REPORT
from src.modeling.train_sales_regression import (
    CATEGORY_FIELDS, EXAMPLE_PS4, MIN_CATEGORY_COUNT, RIDGE_PENALTY, SALES_SCALE_MILLION, fit_ridge,
)

OUTPUT = ROOT / "reports" / "r13_ps4_holdout" / "ps4_holdout_evaluation.json"
RANK_RESOLUTION = Decimal("0.01")


def error_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    if actual.ndim != 1 or actual.shape != predicted.shape or not actual.size:
        raise ValueError("Evaluation requires matching nonempty vectors of observed and predicted sales.")
    errors = actual - predicted
    squared_error = float(np.square(errors).sum())
    total_variation = float(np.square(actual - actual.mean()).sum())
    return {
        "mae_million": f"{np.abs(errors).mean():.6f}",
        "rmse_million": f"{np.sqrt(squared_error / actual.size):.6f}",
        "r2": f"{1.0 - squared_error / total_variation:.6f}" if np.any(actual != actual[0]) else None,
    }


def leading_regions(sales) -> list[str]:
    rounded = [Decimal(str(value)).quantize(RANK_RESOLUTION, rounding=ROUND_HALF_UP) for value in sales]
    largest = max(rounded)
    return [region for region, value in zip(REGION_TARGETS, rounded, strict=True) if value == largest]


def leading_region(sales) -> str | None:
    leaders = leading_regions(sales)
    return leaders[0] if len(leaders) == 1 else None


def score_leaders(actual: list[str | None], predicted: list[str | None]) -> dict:
    pairs = [(truth, guess) for truth, guess in zip(actual, predicted, strict=True) if truth is not None]
    correct = Counter(truth for truth, guess in pairs if truth == guess)
    prediction_counts = Counter(predicted)
    hits = sum(correct.values())
    return {
        "correct_on_unique_actual": hits,
        "predicted_ties": prediction_counts[None],
        "predicted_ties_on_unique_actual": sum(guess is None for _, guess in pairs),
        "predicted_unique_leaders": {target: prediction_counts[target] for target in REGION_TARGETS},
        "correct_by_actual_region": {target: correct[target] for target in REGION_TARGETS},
        "accuracy_pct": f"{100 * hits / len(pairs):.6f}" if pairs else None,
    }


def verify_frozen_plan(splits: dict, manifest: dict) -> dict:
    source_sha = manifest["artifacts_sha256"]["games_main.csv"]
    frozen_split = json.loads(R09_REPORT.read_text(encoding="utf-8"))
    frozen_validation = json.loads(R12_REPORT.read_text(encoding="utf-8"))
    split_digests = {name: record_ids_sha256(splits[name]) for name in ("train", "test")}
    split_fields = {
        "dataset_version": manifest["dataset_version"],
        "games_main_sha256": source_sha,
        "train_release_years_inclusive": list(TRAIN_YEARS),
        "test_candidate_release_years_inclusive": list(TEST_YEARS),
    }
    if any(frozen_split[field] != value for field, value in split_fields.items()):
        raise ValueError("Data version or release windows do not match the frozen R09 split.")
    if any(frozen_split["splits"][name]["record_ids_sha256"] != digest for name, digest in split_digests.items()):
        raise ValueError("Training or holdout records do not match the frozen R09 membership.")

    fit_fields = {
        "dataset_version": manifest["dataset_version"],
        "games_main_sha256": source_sha,
        "training_record_ids_sha256": split_digests["train"],
        "training_release_years_inclusive": list(TRAIN_YEARS),
        "fit_scope": "all_platforms",
        "feature_fields": [*CATEGORY_FIELDS, "release_year"],
        "min_category_count": MIN_CATEGORY_COUNT,
        "ridge_penalty": RIDGE_PENALTY,
        "target_log1p_scale_million": SALES_SCALE_MILLION,
    }
    if any(frozen_validation[field] != value for field, value in fit_fields.items()):
        raise ValueError("Data or model settings do not match the frozen R12 configuration.")
    return {**fit_fields, "holdout_record_ids_sha256": split_digests["test"],
            "holdout_release_years_inclusive": list(TEST_YEARS)}


def evaluate_ps4(training: list[GameRecord], holdout: list[GameRecord]) -> dict:
    ps4 = [row for row in holdout if row["console_key"] == "ps4"]
    comparable = [row["regional_status"] == "comparable" for row in ps4]
    common = [row for row, include in zip(ps4, comparable, strict=True) if include]
    predictions = {method: np.empty((len(ps4), len(REGION_TARGETS))) for method in ("median_baseline", "ridge")}
    example = {**EXAMPLE_PS4, "release_year": "2017"}
    demo_sales = {method: [] for method in predictions}
    metrics = {}
    for index, target in enumerate(REGION_TARGETS):
        fitting = observed_target_records(training, target)
        fit_sales = np.array([float(row[target]) for row in fitting])
        baseline = float(np.median(fit_sales))
        model = fit_ridge(fitting, fit_sales)
        predictions["median_baseline"][:, index] = baseline
        predictions["ridge"][:, index] = model.predict(ps4)
        demo_sales["median_baseline"].append(baseline)
        demo_sales["ridge"].append(model.predict([example])[0])

        observed = [row[target] != "" for row in ps4]
        eligible = [row for row, include in zip(ps4, observed, strict=True) if include]
        actual = np.array([float(row[target]) for row in eligible])
        metrics[target] = {
            "train": count_records_and_titles(fitting),
            "test": count_records_and_titles(eligible),
            "test_record_ids_sha256": record_ids_sha256(eligible),
            "fit_median_million": f"{baseline:.6f}",
            **{method: error_metrics(actual, values[observed, index]) for method, values in predictions.items()},
        }

    actual_leaders = [leading_region(row[target] for target in REGION_TARGETS) for row in common]
    actual_counts = Counter(actual_leaders)
    return {
        "ps4_holdout": count_records_and_titles(ps4),
        "ps4_holdout_record_ids_sha256": record_ids_sha256(ps4),
        "regional_metrics": metrics,
        "leading_region": {
            "four_region_comparable": count_records_and_titles(common),
            "comparable_record_ids_sha256": record_ids_sha256(common),
            "sales_resolution_million": str(RANK_RESOLUTION),
            "unique_actual": len(common) - actual_counts[None],
            "actual_ties": actual_counts[None],
            "actual_unique_leaders": {target: actual_counts[target] for target in REGION_TARGETS},
            **{
                method: score_leaders(actual_leaders, [leading_region(row) for row in values[comparable]])
                for method, values in predictions.items()
            },
        },
        "illustrative_ps4_prediction": {
            "input": example,
            **{
                method: {
                    "sales_million": {key: f"{value:.6f}" for key, value in zip(REGION_TARGETS, values, strict=True)},
                    "leading_region_at_reported_resolution": leading_region(values),
                }
                for method, values in demo_sales.items()
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        rows, manifest = load_main_records(args.input_dir)
        splits = split_model_records(rows)
        frozen = verify_frozen_plan(splits, manifest)
        result = evaluate_ps4(splits["train"], splits["test"])
        write_json_report(args.output, {**frozen, "sales_unit": "million copies", **result})
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"PS4 holdout evaluation failed: {error}\n")

    print("PS4 target   Test rows    Median MAE     Ridge MAE (million copies)")
    for target, region in result["regional_metrics"].items():
        print(f"{target:<12} {region['test']['records']:>8} {region['median_baseline']['mae_million']:>13} "
              f"{region['ridge']['mae_million']:>13}")
    leaders = result["leading_region"]
    print(f"Unique actual leader: {leaders['unique_actual']} of {leaders['four_region_comparable']['records']} comparable records")
    print(f"Correct leaders: median {leaders['median_baseline']['correct_on_unique_actual']}, "
          f"ridge {leaders['ridge']['correct_on_unique_actual']}")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
