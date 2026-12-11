"""Estimate regional cumulative sales for a historical PS4 release scenario."""

import argparse
import json
from dataclasses import dataclass
from decimal import InvalidOperation
from pathlib import Path

import numpy as np

from evaluate_ps4_holdout import OUTPUT as HOLDOUT_REPORT
from evaluate_ps4_holdout import RANK_RESOLUTION, leading_regions, verify_frozen_plan
from sample_data import INPUT_DIR, TRAIN_YEARS, load_main_records, observed_target_records
from split_model_data import REGION_TARGETS, TEST_YEARS, split_model_records
from train_sales_regression import SalesRidge, fit_ridge


def format_estimates(sales: list[float]) -> dict:
    return {
        "sales_million": {target: f"{value:.6f}" for target, value in zip(REGION_TARGETS, sales, strict=True)},
        "leading_regions": leading_regions(sales),
    }


@dataclass(frozen=True)
class PS4Predictor:
    models: dict[str, SalesRidge]
    medians: dict[str, float]
    genres: tuple[str, ...]
    evidence: dict[str, dict]
    dataset_version: str

    def predict(self, year: int, genre: str, *, platform: str = "PS4", publisher: str = "", developer: str = "") -> dict:
        if platform.strip().casefold() != "ps4":
            raise ValueError("Only PS4 has a verified release scenario in this version.")
        if not TEST_YEARS[0] <= year <= TEST_YEARS[1]:
            raise ValueError(f"Release year must be between {TEST_YEARS[0]} and {TEST_YEARS[1]} for the verified PS4 scenario.")
        genres_by_name = {name.casefold(): name for name in self.genres}
        selected_genre = genres_by_name.get(genre.strip().casefold())
        if selected_genre is None:
            raise ValueError(f"Choose a genre present in the training sample: {', '.join(self.genres)}.")

        release = {
            "console_key": "ps4", "genre": selected_genre, "release_year": str(year),
            "publisher": publisher.strip(), "developer": developer.strip(),
        }
        ridge = [float(self.models[target].predict([release])[0]) for target in REGION_TARGETS]
        baseline = [self.medians[target] for target in REGION_TARGETS]
        return {
            "input": release,
            "dataset_version": self.dataset_version,
            "sales_unit": "million copies",
            "training_release_years_inclusive": list(TRAIN_YEARS),
            "evaluated_release_years_inclusive": list(TEST_YEARS),
            "ranking_resolution_million": str(RANK_RESOLUTION),
            "ridge": format_estimates(ridge),
            "median_baseline": format_estimates(baseline),
            "ps4_holdout_evidence": self.evidence,
        }


def load_ps4_predictor(input_dir: Path = INPUT_DIR) -> PS4Predictor:
    records, manifest = load_main_records(input_dir)
    splits = split_model_records(records)
    frozen = verify_frozen_plan(splits, manifest)
    report = json.loads(HOLDOUT_REPORT.read_text(encoding="utf-8"))
    if any(report.get(field) != value for field, value in frozen.items()):
        raise ValueError("The R13 evaluation report does not match the verified dataset and model settings.")

    training = splits["train"]
    models = {}
    medians = {}
    evidence = {}
    for target in REGION_TARGETS:
        observed = observed_target_records(training, target)
        sales = np.array([float(row[target]) for row in observed])
        models[target] = fit_ridge(observed, sales)
        medians[target] = float(np.median(sales))

        region = report["regional_metrics"][target]
        evidence[target] = {
            "records": region["test"]["records"],
            "median_mae_million": region["median_baseline"]["mae_million"],
            "ridge_mae_million": region["ridge"]["mae_million"],
        }

    genres = tuple(sorted({row["genre"].strip() for row in training if row["genre"].strip()}))
    return PS4Predictor(models, medians, genres, evidence, manifest["dataset_version"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", required=True, type=int, help="Release year from 2016 to 2018.")
    parser.add_argument("--genre", required=True, help="Genre from the historical training sample.")
    parser.add_argument("--platform", default="PS4", help="Verified platform. Defaults to PS4.")
    parser.add_argument("--publisher", default="", help="Publisher name, if known.")
    parser.add_argument("--developer", default="", help="Developer name, if known.")
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    args = parser.parse_args()

    try:
        predictor = load_ps4_predictor(args.input_dir)
        result = predictor.predict(args.year, args.genre, platform=args.platform, publisher=args.publisher, developer=args.developer)
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"PS4 prediction failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
