"""Estimate regional cumulative sales for evaluated historical platforms."""

import argparse
import json
from dataclasses import dataclass, field
from decimal import InvalidOperation
from pathlib import Path

import numpy as np

from src.modeling.evaluate_historical_windows import HISTORICAL_WINDOWS, OUTPUT as HISTORICAL_REPORT
from src.modeling.evaluate_historical_windows import model_settings, split_historical_window, window_metadata
from src.modeling.evaluate_platform_holdouts import MIN_HOLDOUT_LABELS, OUTPUT as PLATFORM_REPORT, group_by_platform
from src.modeling.evaluate_ps4_holdout import OUTPUT as HOLDOUT_REPORT
from src.modeling.evaluate_ps4_holdout import RANK_RESOLUTION, leading_regions, verify_frozen_plan
from src.data.sample_data import INPUT_DIR, TRAIN_YEARS, GameRecord, load_main_records, observed_target_records, record_ids_sha256
from src.modeling.split_model_data import REGION_TARGETS, TEST_YEARS, split_model_records
from src.modeling.train_sales_regression import MIN_CATEGORY_COUNT, SalesRidge, fit_ridge

PLATFORM_LABELS = {"ps4": "PS4", "3ds": "3DS", "psv": "PS Vita", "ds": "DS", "ps3": "PS3",
                   "psp": "PSP", "wii": "Wii", "x360": "Xbox 360"}


def platform_label(key: str) -> str:
    return PLATFORM_LABELS.get(key, key.upper())


def platform_key(name: str) -> str:
    normalized = name.strip().casefold()
    labels = {label.casefold(): key for key, label in PLATFORM_LABELS.items()}
    return labels.get(normalized, normalized)


def format_estimates(sales: list[float]) -> dict:
    return {
        "sales_million": {target: f"{value:.6f}" for target, value in zip(REGION_TARGETS, sales, strict=True)},
        "leading_regions": leading_regions(sales),
    }


@dataclass(frozen=True)
class WindowPredictor:
    models: dict[str, SalesRidge]
    medians: dict[str, float]
    genres: tuple[str, ...]
    evidence: dict[str, dict]
    dataset_version: str
    additional_evidence: dict[str, dict[str, dict]] = field(default_factory=dict)
    training_years: tuple[int, int] = TRAIN_YEARS
    evaluation_years: tuple[int, int] = TEST_YEARS

    @property
    def platforms(self) -> tuple[str, ...]:
        ps4 = ("ps4",) if self.evidence else ()
        return (*ps4, *self.additional_evidence)

    def predict(self, year: int, genre: str, *, platform: str = "PS4", publisher: str = "", developer: str = "") -> dict:
        key = platform_key(platform)
        evidence = self.evidence if key == "ps4" else self.additional_evidence.get(key)
        start, end = self.evaluation_years
        if not evidence:
            available = ", ".join(map(platform_label, self.platforms))
            raise ValueError(f"Choose an evaluated platform: {available}.")
        if not start <= year <= end:
            raise ValueError(f"Release year must be between {start} and {end} for evaluated scenarios.")
        genres_by_name = {name.casefold(): name for name in self.genres}
        selected_genre = genres_by_name.get(genre.strip().casefold())
        if selected_genre is None:
            raise ValueError(f"Choose a genre present in the training sample: {', '.join(self.genres)}.")

        release = {
            "console_key": key, "genre": selected_genre, "release_year": str(year),
            "publisher": publisher.strip(), "developer": developer.strip(),
        }
        ridge = [float(self.models[target].predict([release])[0]) for target in REGION_TARGETS]
        baseline = [self.medians[target] for target in REGION_TARGETS]
        evidence_key = "ps4_holdout_evidence" if key == "ps4" else "platform_holdout_evidence"
        return {
            "input": release,
            "dataset_version": self.dataset_version,
            "sales_unit": "million copies",
            "training_release_years_inclusive": list(self.training_years),
            "evaluated_release_years_inclusive": list(self.evaluation_years),
            "ranking_resolution_million": str(RANK_RESOLUTION),
            "ridge": format_estimates(ridge),
            "median_baseline": format_estimates(baseline),
            evidence_key: evidence,
        }


# Keep the original single-window interface available to existing callers.
PS4Predictor = WindowPredictor


@dataclass(frozen=True)
class HistoricalPredictor:
    windows: tuple[WindowPredictor, ...]
    publishers: tuple[str, ...]
    developers: tuple[str, ...]

    @property
    def platforms(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(key for window in reversed(self.windows) for key in window.platforms))

    def years_for(self, platform: str) -> tuple[int, ...]:
        key = platform_key(platform)
        return tuple(year for window in self.windows if key in window.platforms
                     for year in range(window.evaluation_years[0], window.evaluation_years[1] + 1))

    def window_for(self, platform: str, year: int) -> WindowPredictor:
        key = platform_key(platform)
        if key not in self.platforms:
            available = ", ".join(map(platform_label, self.platforms))
            raise ValueError(f"Choose an evaluated platform: {available}.")
        for window in self.windows:
            if key in window.platforms and window.evaluation_years[0] <= year <= window.evaluation_years[1]:
                return window
        years = ", ".join(map(str, self.years_for(key)))
        raise ValueError(f"Evaluated release years for {platform_label(key)}: {years}.")

    def genres_for(self, platform: str, year: int) -> tuple[str, ...]:
        return self.window_for(platform, year).genres

    def predict(self, year: int, genre: str, *, platform: str = "PS4", publisher: str = "", developer: str = "") -> dict:
        window = self.window_for(platform, year)
        return window.predict(year, genre, platform=platform, publisher=publisher, developer=developer)


def read_platform_evidence(splits: dict, report: dict, *, report_name: str) -> dict[str, dict[str, dict]]:
    if report["eligibility"] != {
        "minimum_training_labels_per_target": MIN_CATEGORY_COUNT,
        "minimum_holdout_labels_per_target": MIN_HOLDOUT_LABELS,
    }:
        raise ValueError(f"The {report_name} evaluation report uses different coverage thresholds.")

    train_platforms = group_by_platform(splits["train"])
    test_platforms = group_by_platform(splits["test"])
    evidence_by_platform = {}
    for key in sorted(train_platforms.keys() & test_platforms.keys()):
        training_counts = {target: len(observed_target_records(train_platforms[key], target)) for target in REGION_TARGETS}
        test_targets = {target: observed_target_records(test_platforms[key], target) for target in REGION_TARGETS}
        if any(training_counts[target] < MIN_CATEGORY_COUNT or len(test_targets[target]) < MIN_HOLDOUT_LABELS
               for target in REGION_TARGETS):
            continue
        platform = report["platforms"][key]
        if not platform["eligible"]:
            raise ValueError(f"{report_name} coverage contradicts the split for {platform_label(key)}.")

        evidence = {}
        for target in REGION_TARGETS:
            region = platform["regional_metrics"][target]
            test_records = test_targets[target]
            test_count = len(test_records)
            if ((region["train_records"], region["test_records"]) != (training_counts[target], test_count)
                    or region["test_record_ids_sha256"] != record_ids_sha256(test_records)):
                raise ValueError(f"{report_name} label evidence contradicts the split for {platform_label(key)} and {target}.")
            evidence[target] = {
                "records": test_count,
                "median_mae_million": region["median_baseline"]["mae_million"],
                "ridge_mae_million": region["ridge"]["mae_million"],
            }
        evidence_by_platform[key] = evidence
    if list(evidence_by_platform) != report["supported_platforms"]:
        raise ValueError(f"The {report_name} list of eligible platforms does not match the split.")
    return evidence_by_platform


def load_additional_evidence(splits: dict, frozen: dict) -> dict[str, dict[str, dict]]:
    report = json.loads(PLATFORM_REPORT.read_text(encoding="utf-8"))
    if any(report.get(name) != value for name, value in frozen.items()):
        raise ValueError("The R19 evaluation report does not match the verified dataset and model settings.")
    evidence = read_platform_evidence(splits, report, report_name="R19")
    evidence.pop("ps4", None)
    return evidence


def fit_window(training: list[GameRecord], dataset_version: str, evidence_by_platform: dict,
               training_years: tuple[int, int], evaluation_years: tuple[int, int]) -> WindowPredictor:
    models = {}
    medians = {}
    for target in REGION_TARGETS:
        observed = observed_target_records(training, target)
        sales = np.array([float(row[target]) for row in observed])
        models[target] = fit_ridge(observed, sales)
        medians[target] = float(np.median(sales))
    genres = category_values(training, "genre")
    other_platforms = {key: evidence for key, evidence in evidence_by_platform.items() if key != "ps4"}
    return WindowPredictor(models, medians, genres, evidence_by_platform.get("ps4", {}), dataset_version,
                           other_platforms, training_years, evaluation_years)


def category_values(records: list[GameRecord], field: str) -> tuple[str, ...]:
    values = {row[field].strip() for row in records if row[field].strip()}
    return tuple(sorted(values, key=lambda value: (value.casefold(), value)))


def load_latest_window(splits: dict, manifest: dict, *, multi_platform: bool) -> WindowPredictor:
    frozen = verify_frozen_plan(splits, manifest)
    report = json.loads(HOLDOUT_REPORT.read_text(encoding="utf-8"))
    if any(report.get(field) != value for field, value in frozen.items()):
        raise ValueError("The R13 evaluation report does not match the verified dataset and model settings.")
    additional = load_additional_evidence(splits, frozen) if multi_platform else {}

    evidence = {}
    for target in REGION_TARGETS:
        region = report["regional_metrics"][target]
        evidence[target] = {
            "records": region["test"]["records"],
            "median_mae_million": region["median_baseline"]["mae_million"],
            "ridge_mae_million": region["ridge"]["mae_million"],
        }

    return fit_window(splits["train"], manifest["dataset_version"], {"ps4": evidence, **additional}, TRAIN_YEARS, TEST_YEARS)


def _load_predictor(input_dir: Path, *, multi_platform: bool) -> WindowPredictor:
    records, manifest = load_main_records(input_dir)
    return load_latest_window(split_model_records(records), manifest, multi_platform=multi_platform)


def load_ps4_predictor(input_dir: Path = INPUT_DIR) -> PS4Predictor:
    return _load_predictor(input_dir, multi_platform=False)


def load_platform_predictor(input_dir: Path = INPUT_DIR) -> PS4Predictor:
    return _load_predictor(input_dir, multi_platform=True)


def load_historical_predictor(input_dir: Path = INPUT_DIR) -> HistoricalPredictor:
    records, manifest = load_main_records(input_dir)
    latest_splits = split_model_records(records)
    latest = load_latest_window(latest_splits, manifest, multi_platform=True)
    report = json.loads(HISTORICAL_REPORT.read_text(encoding="utf-8"))
    version = manifest["dataset_version"]
    expected = {"dataset_version": version, "input_sha256": manifest["artifacts_sha256"]["games_main.csv"],
                **model_settings()}
    if any(report.get(name) != value for name, value in expected.items()):
        raise ValueError("The R20 evaluation report does not match the verified dataset and model settings.")

    windows = []
    for years in HISTORICAL_WINDOWS:
        splits = split_historical_window(records, years)
        period = f"{years[0]}-{years[1]}"
        evaluation = report["windows"][period]
        if any(evaluation.get(name) != value for name, value in window_metadata(splits, years).items()):
            raise ValueError(f"The R20 report does not match the verified split for {period}.")
        evidence = read_platform_evidence(splits, evaluation, report_name=f"R20 {period}")
        if evidence:
            windows.append(fit_window(splits["train"], version, evidence, (TRAIN_YEARS[0], years[0] - 1), years))

    recent_training = latest_splits["train"]
    return HistoricalPredictor((*windows, latest), category_values(recent_training, "publisher"),
                               category_values(recent_training, "developer"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", required=True, type=int, help="Historical release year evaluated for the platform.")
    parser.add_argument("--genre", required=True, help="Genre from the corresponding training window.")
    parser.add_argument("--platform", default="PS4", help="Evaluated platform, such as PS4, 3DS, PS3, or Xbox 360.")
    parser.add_argument("--publisher", default="", help="Publisher name, if known.")
    parser.add_argument("--developer", default="", help="Developer name, if known.")
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    args = parser.parse_args()

    try:
        predictor = load_historical_predictor(args.input_dir)
        result = predictor.predict(args.year, args.genre, platform=args.platform, publisher=args.publisher, developer=args.developer)
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Sales prediction failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
