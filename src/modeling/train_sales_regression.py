"""Fit and validate a ridge regression for North American video game sales."""

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.modeling.evaluate_median_baseline import TARGET, grouped_validation_folds, summarize_baseline
from src.data.sample_data import (
    INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord, load_main_records,
    observed_target_records, record_ids_sha256, write_json_report,
)
from src.modeling.split_model_data import split_model_records

CATEGORY_FIELDS = ("console_key", "genre", "publisher", "developer")
MIN_CATEGORY_COUNT = 10
RIDGE_PENALTY = 10.0
SALES_SCALE_MILLION = 0.01
OUTPUT = ROOT / "reports" / "r11_sales_regression" / "na_ridge_regression.json"
EXAMPLE_PS4 = {
    "console_key": "ps4", "genre": "Action", "publisher": "Example Studio (unseen)",
    "developer": "", "release_year": "2015",
}


@dataclass(frozen=True)
class FeatureEncoder:
    feature_names: tuple[str, ...]
    category_columns: dict[str, dict[str | None, int]]
    year_mean: float
    year_scale: float

    def transform(self, records: list[GameRecord]) -> np.ndarray:
        matrix = np.zeros((len(records), len(self.feature_names)))
        matrix[:, 0] = 1.0
        years = np.array([float(row["release_year"]) for row in records])
        matrix[:, 1] = (years - self.year_mean) / self.year_scale

        for index, row in enumerate(records):
            for field, columns in self.category_columns.items():
                value = row[field].strip()
                matrix[index, columns.get(value, columns[None])] = 1.0
        return matrix


def fit_feature_encoder(records: list[GameRecord]) -> FeatureEncoder:
    names = ["intercept", "release_year_standardized"]
    category_columns = {}
    for field in CATEGORY_FIELDS:
        counts = Counter(row[field].strip() for row in records)
        frequent = sorted(value for value, count in counts.items() if value and count >= MIN_CATEGORY_COUNT)
        columns = {}
        for value in frequent:
            columns[value] = len(names)
            names.append(f"{field}={value}")
        columns[""] = len(names)
        names.append(f"{field} [missing]")
        columns[None] = len(names)
        names.append(f"{field} [rare or unseen]")
        category_columns[field] = columns

    years = np.array([float(row["release_year"]) for row in records])
    return FeatureEncoder(tuple(names), category_columns, float(years.mean()), float(years.std()) or 1.0)


@dataclass(frozen=True)
class SalesRidge:
    encoder: FeatureEncoder
    coefficients: np.ndarray
    nonconstant_features: int

    def predict(self, records: list[GameRecord]) -> np.ndarray:
        log_sales = self.encoder.transform(records) @ self.coefficients
        return np.maximum(np.expm1(log_sales) * SALES_SCALE_MILLION, 0)


def fit_ridge(records: list[GameRecord], sales: np.ndarray) -> SalesRidge:
    encoder = fit_feature_encoder(records)
    matrix = encoder.transform(records)
    log_sales = np.log1p(sales / SALES_SCALE_MILLION)
    system = matrix.T @ matrix
    feature_count = matrix.shape[1] - 1
    system[1:, 1:] += RIDGE_PENALTY * np.eye(feature_count)
    coefficients = np.linalg.solve(system, matrix.T @ log_sales)
    nonconstant = int(np.count_nonzero(np.ptp(matrix[:, 1:], axis=0)))
    return SalesRidge(encoder, coefficients, nonconstant)


def explain_example(model: SalesRidge) -> dict:
    example = EXAMPLE_PS4.copy()
    encoded = model.encoder.transform([example])[0]
    active = {
        name: round(float(value), 6)
        for name, value in zip(model.encoder.feature_names, encoded, strict=True)
        if value != 0 or name == "release_year_standardized"
    }
    return {
        "input": example,
        "active_features": active,
        "predicted_sales_million": f"{model.predict([example])[0]:.6f}",
    }


def summarize_regression(training: list[GameRecord], target: str = TARGET, *, include_ps4: bool = False) -> dict:
    baseline = summarize_baseline(training, target)
    observed = observed_target_records(training, target)
    folds = grouped_validation_folds(observed)
    results = []
    total_absolute_error = 0.0
    ps4_records = []
    ps4_median_error = 0.0
    ps4_ridge_error = 0.0
    for index, (validation, reference) in enumerate(zip(folds, baseline["folds"], strict=True)):
        fitting = [row for fold in folds[:index] + folds[index + 1:] for row in fold]
        fit_sales = np.array([float(row[target]) for row in fitting])
        validation_sales = np.array([float(row[target]) for row in validation])
        model = fit_ridge(fitting, fit_sales)
        errors = np.abs(model.predict(validation) - validation_sales)
        absolute_error = float(errors.sum())
        total_absolute_error += absolute_error
        if include_ps4:
            ps4 = [row["console_key"] == "ps4" for row in validation]
            ps4_records.extend(row for row, eligible in zip(validation, ps4, strict=True) if eligible)
            ps4_median_error += float(np.abs(validation_sales[ps4] - np.median(fit_sales)).sum())
            ps4_ridge_error += float(errors[ps4].sum())
        results.append({
            "fold": reference["fold"],
            "fit_records": len(fitting),
            "validation_records": len(validation),
            "validation_record_ids_sha256": record_ids_sha256(validation),
            "encoded_features": len(model.encoder.feature_names) - 1,
            "nonconstant_features": model.nonconstant_features,
            "median_mae_million": reference["mae_million"],
            "ridge_mae_million": f"{absolute_error / len(validation):.6f}",
        })

    full_model = fit_ridge(observed, np.array([float(row[target]) for row in observed]))
    report = {
        "observed_target_records": len(observed),
        "observed_title_groups": baseline["observed_title_groups"],
        "median_validation_mae_million": baseline["validation_mae_million"],
        "ridge_validation_mae_million": f"{total_absolute_error / len(observed):.6f}",
        "folds": results,
        "illustrative_training_window_prediction": explain_example(full_model),
    }
    if include_ps4:
        count = len(ps4_records)
        report["full_training_median_million"] = baseline["full_training_median_million"]
        report["ps4_validation"] = {
            "records": count,
            "title_groups": len({row["title_group"] for row in ps4_records}),
            "record_ids_sha256": record_ids_sha256(ps4_records),
            "median_mae_million": f"{ps4_median_error / count:.6f}" if count else None,
            "ridge_mae_million": f"{ps4_ridge_error / count:.6f}" if count else None,
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        rows, manifest = load_main_records(args.input_dir)
        training = split_model_records(rows)["train"]
        summary = summarize_regression(training)
        write_json_report(args.output, {
            "dataset_version": manifest["dataset_version"],
            "games_main_sha256": manifest["artifacts_sha256"]["games_main.csv"],
            "training_record_ids_sha256": record_ids_sha256(training),
            "training_release_years_inclusive": list(TRAIN_YEARS),
            "target": TARGET,
            "scope": "all_platforms",
            "validation_group": "title_group",
            "feature_fields": [*CATEGORY_FIELDS, "release_year"],
            "min_category_count": MIN_CATEGORY_COUNT,
            "ridge_penalty": RIDGE_PENALTY,
            "target_log1p_scale_million": SALES_SCALE_MILLION,
            **summary,
        })
    except (OSError, ValueError, KeyError, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Sales regression failed: {error}\n")

    print(f"Median baseline MAE: {summary['median_validation_mae_million']} million copies")
    print(f"Ridge regression MAE: {summary['ridge_validation_mae_million']} million copies")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
