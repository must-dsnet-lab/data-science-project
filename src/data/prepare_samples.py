"""Build the full audit table and the historical analysis sample from Raw."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from src.data.audit_dates_keys import DATE_COLUMNS, KEY_COLUMNS, build_record_keys, parse_dates
from src.data.audit_missing_values import SALES_FIELDS, numeric_values
from src.data.compare_sources import RAW_CSV, read_snapshot

RAW_SHA256 = "33780cc77d2395d82628c6f9120cc0905355a4804d5616dee06bdae414aff0d1"
OUTPUT_DIR = RAW_CSV.parent.parent / "processed-rebuild"
MAIN_YEARS = (2000, 2018)
REGION_FIELDS = SALES_FIELDS[1:]
REGION_TOLERANCE = 0.025
MAIN_REASONS = [
    "exact_duplicate",
    "missing_or_invalid_release_date",
    "outside_main_window",
    "missing_or_invalid_total_sales",
    "missing_title_or_console",
]


def build_audit_table(raw: pd.DataFrame) -> pd.DataFrame:
    text = raw.apply(lambda column: column.str.strip())
    audit = text.mask(text.eq(""))
    for field in ["critic_score", *SALES_FIELDS]:
        values = numeric_values(raw[field])
        valid = np.isfinite(values) & values.ge(0)
        if field == "critic_score":
            valid &= values.le(10)
        audit[field] = values.where(valid)
    for field in DATE_COLUMNS:
        audit[field] = parse_dates(raw[field])

    audit.insert(0, "source_row", range(1, len(audit) + 1))
    audit.insert(0, "record_id", audit["source_row"].map("vgc-{:06d}".format))
    keys = build_record_keys(raw)
    audit[KEY_COLUMNS] = keys[KEY_COLUMNS]
    audit["release_year"] = audit["release_date"].dt.year.astype("Int64")
    audit["critic_score_observed"] = audit["critic_score"].notna()
    audit["publisher_suspect"] = audit["publisher"].eq("08-Apr")
    audit["exact_duplicate"] = keys["exact_duplicate"]
    audit["title_console_conflict"] = keys["title_console_conflict"]

    in_window = audit["release_year"].between(*MAIN_YEARS).fillna(False).astype(bool)
    audit["in_main_window"] = in_window
    audit["main_exclusion"] = np.select(
        [
            audit["exact_duplicate"],
            audit["release_date"].isna(),
            ~in_window,
            audit["total_sales"].isna(),
            audit[KEY_COLUMNS].isna().any(axis=1),
        ],
        MAIN_REASONS,
        default="included",
    )

    regional_sum = audit[REGION_FIELDS].sum(axis=1, min_count=len(REGION_FIELDS))
    delta = (regional_sum - audit["total_sales"]).round(10)
    audit["region_total_delta"] = delta
    audit["regional_status"] = np.select(
        [
            delta.isna(),
            audit["total_sales"].le(0),
            regional_sum.le(0),
            delta.abs().gt(REGION_TOLERANCE),
        ],
        ["missing_or_invalid_sales", "nonpositive_total", "nonpositive_regional_sum", "regional_total_mismatch"],
        default="comparable",
    )
    return audit


def cleaning_ledger(audit: pd.DataFrame) -> pd.DataFrame:
    order = ["included", *MAIN_REASONS]
    counts = audit["main_exclusion"].value_counts().reindex(order, fill_value=0)
    ledger = counts.rename_axis("main_exclusion").reset_index(name="records")
    ledger["input_records"] = len(audit)
    ledger["share_of_input"] = ledger["records"] / len(audit)
    return ledger


def write_bundle(staged: Path, raw_info: dict, audit: pd.DataFrame) -> dict:
    main = audit.loc[audit["main_exclusion"].eq("included")]
    tables = {
        "games_audited.csv": audit,
        "games_main.csv": main,
        "cleaning_ledger.csv": cleaning_ledger(audit),
    }
    hashes = {}
    for name, table in tables.items():
        path = staged / name
        table.to_csv(path, index=False, encoding="utf-8", date_format="%Y-%m-%d", lineterminator="\n")
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()

    manifest = {
        "dataset_version": "r06-rebuild",
        "raw": raw_info,
        "main_release_years_inclusive": list(MAIN_YEARS),
        "sales_unit": "million copies",
        "regional_reconciliation_tolerance": REGION_TOLERANCE,
        "counts": {
            "audited": len(audit),
            "main": len(main),
            "audited_regional_comparable": int(audit["regional_status"].eq("comparable").sum()),
            "main_regional_comparable": int(main["regional_status"].eq("comparable").sum()),
            "main_with_observed_score": int(main["critic_score_observed"].sum()),
            "main_zero_total_sales": int(main["total_sales"].eq(0).sum()),
        },
        "artifacts_sha256": hashes,
    }
    (staged / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def publish_bundle(staged: Path, output_dir: Path) -> None:
    if not output_dir.exists():
        try:
            staged.rename(output_dir)
            return
        except OSError:
            if not output_dir.is_dir():
                raise

    expected = {path.name for path in staged.iterdir()}
    if output_dir.is_dir() and {path.name for path in output_dir.iterdir()} == expected:
        if all(
            (output_dir / name).is_file() and (output_dir / name).read_bytes() == (staged / name).read_bytes()
            for name in expected
        ):
            return
    raise FileExistsError(f"Output directory contains different files: {output_dir}. Choose a new --output-dir.")


def prepare_samples(raw_csv: Path, output_dir: Path) -> dict:
    raw, raw_info = read_snapshot(raw_csv)
    if raw_info["sha256"] != RAW_SHA256:
        raise ValueError(f"Raw SHA-256 mismatch: expected {RAW_SHA256}, got {raw_info['sha256']}.")

    audit = build_audit_table(raw)
    output_dir = output_dir.resolve()
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".prepare-r06-", dir=output_dir.parent) as temp:
        staged = Path(temp) / "bundle"
        staged.mkdir()
        manifest = write_bundle(staged, raw_info, audit)
        publish_bundle(staged, output_dir)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW_CSV)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    try:
        manifest = prepare_samples(args.raw, args.output_dir)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Sample preparation failed: {error}\n")

    print(json.dumps({"output_dir": str(args.output_dir.resolve()), **manifest["counts"]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
