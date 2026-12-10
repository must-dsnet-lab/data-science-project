"""Fix a chronological holdout of game titles unseen in the training period."""

import argparse
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

from sample_data import INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord, load_main_records

TEST_YEARS = (2016, 2018)
REGION_TARGETS = ("na_sales", "jp_sales", "pal_sales", "other_sales")
OUTPUT = ROOT / "reports" / "r09_model_split" / "split_summary.json"


def split_model_records(records: list[GameRecord]) -> dict[str, list[GameRecord]]:
    train = []
    later = []
    record_ids = set()
    for row in records:
        record_id = row["record_id"]
        if not record_id or record_id in record_ids:
            raise ValueError(f"Missing or duplicate record ID: {record_id!r}.")
        if not row["title_group"]:
            raise ValueError(f"Missing title group for {record_id}.")
        record_ids.add(record_id)

        release_year = int(row["release_year"])
        if TRAIN_YEARS[0] <= release_year <= TRAIN_YEARS[1]:
            train.append(row)
        elif TEST_YEARS[0] <= release_year <= TEST_YEARS[1]:
            later.append(row)
        else:
            raise ValueError(f"Release year {release_year} is outside the main window for {record_id}.")

    train_titles = {row["title_group"] for row in train}
    test = []
    excluded = []
    for row in later:
        if row["title_group"] in train_titles:
            excluded.append(row)
        else:
            test.append(row)

    if not train or not test:
        raise ValueError("The split requires records in both training and unseen-title test sets.")
    return {"train": train, "test": test, "excluded_seen_titles": excluded}


def count_records_and_titles(records: list[GameRecord]) -> dict[str, int]:
    return {"records": len(records), "title_groups": len({row["title_group"] for row in records})}


def summarize_coverage(records: list[GameRecord]) -> dict:
    regions = {}
    for target in REGION_TARGETS:
        # R06 represents missing or invalid values as blanks. Observed zeros are valid labels.
        observed = [row for row in records if row[target] != ""]
        regions[target] = {
            "observed_records": len(observed),
            "observed_title_groups": len({row["title_group"] for row in observed}),
            "missing_records": len(records) - len(observed),
            "zero_records": sum(Decimal(row[target]) == 0 for row in observed),
        }

    comparable = [row for row in records if row["regional_status"] == "comparable"]
    return {
        **count_records_and_titles(records),
        "regions": regions,
        "four_region_comparable": count_records_and_titles(comparable),
    }


def summarize_split(splits: dict[str, list[GameRecord]], manifest: dict) -> dict:
    train_titles = {row["title_group"] for row in splits["train"]}
    test_titles = {row["title_group"] for row in splits["test"]}
    overlap = train_titles & test_titles
    if overlap:
        raise ValueError(f"Training and test sets share {len(overlap)} title groups.")

    summary = {}
    for name, records in splits.items():
        record_ids = "".join(f"{record_id}\n" for record_id in sorted(row["record_id"] for row in records))
        ps4 = [row for row in records if row["console_key"] == "ps4"]
        summary[name] = {
            "record_ids_sha256": hashlib.sha256(record_ids.encode("utf-8")).hexdigest(),
            "all_platforms": summarize_coverage(records),
            "ps4": summarize_coverage(ps4),
        }

    return {
        "dataset_version": manifest["dataset_version"],
        "games_main_sha256": manifest["artifacts_sha256"]["games_main.csv"],
        "train_release_years_inclusive": list(TRAIN_YEARS),
        "test_candidate_release_years_inclusive": list(TEST_YEARS),
        "title_policy": "Preserve the training window and exclude later rows whose title_group occurs in training.",
        "train_test_title_overlap": len(overlap),
        "main_records": sum(len(records) for records in splits.values()),
        "splits": summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    try:
        rows, manifest = load_main_records(args.input_dir)
        report = summarize_split(split_model_records(rows), manifest)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.output.parent) as directory:
            staged = Path(directory) / args.output.name
            staged.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
            staged.replace(args.output)
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Model split failed: {error}\n")

    splits = report["splits"]
    print(f"Train: {splits['train']['all_platforms']['records']:,} records")
    print(f"Test: {splits['test']['all_platforms']['records']:,} unseen-title records")
    print(f"Excluded later rows: {splits['excluded_seen_titles']['all_platforms']['records']:,}")
    print(f"Train/test title overlap: {report['train_test_title_overlap']}")
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
