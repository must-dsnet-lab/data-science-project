"""Measure where sales are observed and how four-region coverage varies with sales."""

import argparse
import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from src.data.sample_data import INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord, load_sample_records, write_json_report
from src.modeling.split_model_data import REGION_TARGETS

OUTPUT_DIR = ROOT / "reports" / "eda_coverage"
BANDS = ("Zero", "Above 0 to below 0.1", "0.1 to below 1", "1 or more")


def percentage(count: int, base: int) -> str:
    return f"{Decimal(100) * count / base:.6f}" if base else ""


def coverage_counts(rows: list[GameRecord]) -> dict:
    main = [row for row in rows if row["main_exclusion"] == "included"]
    total = sum(row["total_sales"] != "" for row in rows)
    comparable = sum(row["regional_status"] == "comparable" for row in main)
    return {
        "raw_records": len(rows), "observed_total_records": total,
        "observed_total_pct_of_raw": percentage(total, len(rows)), "main_records": len(main),
        **{f"{target}_observed_in_main": sum(row[target] != "" for row in main) for target in REGION_TARGETS},
        "comparable_main_records": comparable, "comparable_pct_of_main": percentage(comparable, len(main)),
    }


def sales_band(value: str) -> str:
    amount = Decimal(value)
    if amount == 0:
        return BANDS[0]
    if amount < Decimal("0.1"):
        return BANDS[1]
    if amount < 1:
        return BANDS[2]
    return BANDS[3]


def group_coverage(rows: list[GameRecord], key: str) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[row[key] or "Unknown"].append(row)
    return [{key: value, **coverage_counts(group)} for value, group in sorted(groups.items())]


def band_coverage(main: list[GameRecord]) -> list[dict]:
    groups = {name: [] for name in BANDS}
    for row in main:
        groups[sales_band(row["total_sales"])].append(row)
    records = []
    for name, group in groups.items():
        comparable = [row for row in group if row["regional_status"] == "comparable"]
        records.append({
            "total_sales_band_million": name,
            "main_records": len(group), "comparable_records": len(comparable),
            "comparable_pct_of_main": percentage(len(comparable), len(group)),
            "main_global_sales_million": f"{sum(Decimal(row['total_sales']) for row in group):.2f}",
            "comparable_global_sales_million": f"{sum(Decimal(row['total_sales']) for row in comparable):.2f}",
        })
    return records


def sensitivity(main: list[GameRecord]) -> dict:
    from src.analysis.analyze_global_sales import summarize_sales
    from src.analysis.analyze_regional_sales import summarize_regions

    estimates = {}
    clean = [row for row in main if row["title_console_conflict"] != "True"]
    for scope, rows in (("all_training_main_records", main), ("exclude_flagged_title_platform_records", clean)):
        _, concentration = summarize_sales([Decimal(row["total_sales"]) for row in rows])
        regions = summarize_regions(rows, scope)
        estimates[scope] = {
            "records": len(rows), "title_groups": len({row["title_group"] for row in rows}),
            "top_decile_global_sales_share_pct": concentration["top_decile_sales_share_pct"],
            "comparable_records": regions[0]["comparable_records"],
            "pooled_regional_share_pct": {row["region"]: row["pooled_sales_share_pct"] for row in regions},
        }
    return estimates


def render_bands(rows: list[dict], output: Path) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import PercentFormatter

    figure = Figure(figsize=(9.3, 4.9), facecolor="white")
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    figure.subplots_adjust(left=0.25, right=0.87, top=0.75, bottom=0.22)
    figure.text(0.25, 0.93, "Four-region coverage rose with recorded sales", fontsize=18, weight="bold", color="#14282b")
    figure.text(0.25, 0.865, "2000–2015 releases with observed global sales", fontsize=11, color="#456166")
    values = [float(row["comparable_pct_of_main"] or 0) for row in rows]
    bars = ax.barh(BANDS, values, color="#086b70", height=0.55)
    ax.invert_yaxis()
    for bar, row, value in zip(bars, rows, values, strict=True):
        count = row["comparable_records"]
        base = row["main_records"]
        label = f"{value:.1f}% ({count:,}/{base:,})" if base else "No records"
        ax.text(value + 1.8, bar.get_y() + bar.get_height() / 2, label, va="center", fontsize=9.5, color="#183e42")
    ax.set(xlim=(0, 100), xticks=range(0, 101, 20), xlabel="Share meeting the four-region comparison rule")
    ax.set_ylabel("Global sales (million copies)")
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#dce5e6", linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    figure.text(0.25, 0.075, "Coverage includes the positive-denominator and reconciliation rules.", fontsize=9, color="#52676b")
    figure.savefig(output, dpi=180)


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    try:
        rows, manifest = load_sample_records(args.input_dir, "games_audited.csv")
        training = [row for row in rows if row["release_year"] and TRAIN_YEARS[0] <= int(row["release_year"]) <= TRAIN_YEARS[1]]
        main = [row for row in training if row["main_exclusion"] == "included"]
        bands = band_coverage(main)
        analysis = sensitivity(main)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        write_csv(args.output_dir / "coverage_by_year.csv", group_coverage(rows, "release_year"))
        write_csv(args.output_dir / "training_coverage_by_platform.csv", group_coverage(training, "console_key"))
        write_csv(args.output_dir / "training_sales_band_coverage.csv", bands)
        render_bands(bands, args.output_dir / "four_region_coverage_by_sales.png")
        write_json_report(args.output_dir / "conflict_sensitivity.json", {
            "dataset_version": manifest["dataset_version"],
            "games_audited_sha256": manifest["artifacts_sha256"]["games_audited.csv"],
            "training_years_inclusive": list(TRAIN_YEARS),
            "excluded_flagged_records": len(main) - analysis["exclude_flagged_title_platform_records"]["records"],
            "scenario_results": analysis,
        })
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Sales coverage audit failed: {error}\n")
    print(f"Audited {len(rows):,} Raw records and {len(main):,} training main records. Reports: {args.output_dir}")


if __name__ == "__main__":
    main()
