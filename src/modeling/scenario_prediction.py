"""Estimate unvalidated release scenarios using an evaluated historical reference."""

import argparse
import json
from dataclasses import dataclass
from decimal import InvalidOperation
from pathlib import Path

import numpy as np

from src.modeling.evaluate_platform_holdouts import group_by_platform
from src.modeling.platform_prediction import HistoricalPredictor, load_historical_predictor, platform_key, platform_label
from src.data.sample_data import INPUT_DIR, load_sample_records, observed_target_records
from src.modeling.split_model_data import REGION_TARGETS


# Raw uses these codes for aggregate entries. Xbox Series X|S is recorded separately as xs.
AGGREGATE_CONSOLES = {"all", "series"}
SCENARIO_PLATFORM_LABELS = {"ns": "Switch", "xone": "Xbox One", "xs": "Xbox Series X|S"}
SCENARIO_PLATFORM_KEYS = {label.casefold(): key for key, label in SCENARIO_PLATFORM_LABELS.items()}


def scenario_platform_key(name: str) -> str:
    key = platform_key(name)
    return SCENARIO_PLATFORM_KEYS.get(key, key)


@dataclass(frozen=True)
class ScenarioPredictor:
    historical: HistoricalPredictor
    coverage_by_platform: dict[str, dict[str, int]]
    dataset_version: str
    sales_unit: str

    @property
    def platforms(self) -> tuple[str, ...]:
        evaluated = tuple(key for key in self.historical.platforms if key in self.coverage_by_platform)
        return (*evaluated, *sorted(self.coverage_by_platform.keys() - set(evaluated)))

    @staticmethod
    def platform_label(key: str) -> str:
        return SCENARIO_PLATFORM_LABELS.get(key, platform_label(key))

    def _requested_platform(self, platform: str) -> str:
        key = scenario_platform_key(platform)
        if key not in self.coverage_by_platform:
            raise ValueError(f"Choose an audited platform. Unknown platform: {platform!r}.")
        return key

    def _reference(self, platform: str, year: int, reference_platform: str | None) -> tuple[str, int] | None:
        if type(year) is not int or not 1 <= year <= 9999:
            raise ValueError("Release year must be an integer from 1 to 9999.")

        years = self.historical.years_for(platform)
        if not years:
            if reference_platform is None:
                return None
            platform = scenario_platform_key(reference_platform)
            years = self.historical.years_for(platform)
            if not years:
                options = ", ".join(map(self.platform_label, self.historical.platforms))
                raise ValueError(f"Choose an evaluated reference platform: {options}.")

        return platform, min(years, key=lambda candidate: (abs(candidate - year), candidate))

    def genres_for(self, platform: str, year: int, *, reference_platform: str | None = None) -> tuple[str, ...]:
        reference = self._reference(self._requested_platform(platform), year, reference_platform)
        if reference is None:
            return self.historical.windows[-1].genres
        return self.historical.genres_for(*reference)

    def estimate(self, year: int, genre: str, *, platform: str, publisher: str = "", developer: str = "",
                 reference_platform: str | None = None) -> dict:
        key = self._requested_platform(platform)
        reference = self._reference(key, year, reference_platform)
        release = {"console_key": key, "release_year": year, "genre": genre,
                   "publisher": publisher.strip(), "developer": developer.strip()}
        result = {
            "status": "insufficient_data",
            "input": release,
            "platform_sales_coverage": self.coverage_by_platform[key].copy(),
            "reference": None,
            "ridge": None,
            "sales_unit": self.sales_unit,
            "dataset_version": self.dataset_version,
        }
        if reference is None:
            genres = self.historical.windows[-1].genres
            selected_genre = {name.casefold(): name for name in genres}.get(genre.strip().casefold())
            if selected_genre is None:
                raise ValueError(f"Choose a genre present in the training sample: {', '.join(genres)}.")
            release["genre"] = selected_genre
            return result

        comparison_platform, comparison_year = reference
        comparison = self.historical.predict(
            comparison_year, genre, platform=comparison_platform, publisher=publisher, developer=developer,
        )
        release["genre"] = comparison["input"]["genre"]
        result.update({
            "status": "unvalidated_scenario",
            "reference": {
                "console_key": comparison_platform,
                "release_year": comparison_year,
                "training_release_years_inclusive": comparison["training_release_years_inclusive"],
                "evaluated_release_years_inclusive": comparison["evaluated_release_years_inclusive"],
            },
            "ridge": comparison["ridge"],
        })
        return result


def load_scenario_predictor(historical: HistoricalPredictor, input_dir: Path = INPUT_DIR) -> ScenarioPredictor:
    audited, manifest = load_sample_records(input_dir, "games_audited.csv")
    version = manifest["dataset_version"]
    if any(window.dataset_version != version for window in historical.windows):
        raise ValueError("The audited sample and historical models use different dataset versions.")

    coverage = {
        key: {target: len(observed_target_records(rows, target)) for target in REGION_TARGETS}
        for key, rows in group_by_platform(audited).items()
        if key and key not in AGGREGATE_CONSOLES
    }
    return ScenarioPredictor(historical, coverage, version, manifest["sales_unit"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", required=True, type=int, help="Requested release year.")
    parser.add_argument("--genre", required=True, help="Genre from the corresponding training window.")
    parser.add_argument("--platform", required=True, help="Requested platform from the audited dataset.")
    parser.add_argument("--publisher", default="", help="Publisher name, if known.")
    parser.add_argument("--developer", default="", help="Developer name, if known.")
    parser.add_argument("--reference-platform", help="Evaluated comparison platform for a platform without its own reference.")
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    args = parser.parse_args()

    try:
        predictor = load_scenario_predictor(load_historical_predictor(args.input_dir), args.input_dir)
        result = predictor.estimate(args.year, args.genre, platform=args.platform, publisher=args.publisher,
                                    developer=args.developer, reference_platform=args.reference_platform)
    except (OSError, ValueError, KeyError, InvalidOperation, np.linalg.LinAlgError) as error:
        parser.exit(1, f"Scenario estimation failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
