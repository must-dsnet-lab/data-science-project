"""Compare global sales across supported groups in the training period."""

import argparse
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from statistics import median

from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from src.analysis.analyze_global_sales import load_training_records
from src.data.sample_data import INPUT_DIR, ROOT, TRAIN_YEARS, GameRecord

OUTPUT_DIR = ROOT / "reports" / "eda_global_segments"
MIN_RECORDS = 100
COHORTS = ("2000–2003", "2004–2007", "2008–2011", "2012–2015")
CATEGORIES = (
    ("genre", "genre"),
    ("platform", "console_key"),
    ("publisher", "publisher"),
    ("developer", "developer"),
)
SalesRecord = tuple[GameRecord, Decimal]


def summarize_segment(
    dimension: str,
    label: str,
    status: str,
    labels_represented: int,
    records: list[SalesRecord],
    full_count: int,
    full_sales: Decimal,
) -> dict:
    sales = [value for _, value in records]
    count = len(sales)
    sales_total = sum(sales, Decimal(0))
    summary = {
        "dimension": dimension,
        "group": label,
        "group_status": status,
        "labels_represented": labels_represented,
        "records": count,
        "title_groups": len({row["title_group"] for row, _ in records}),
        "zero_sales_records": sales.count(Decimal(0)),
        "record_share_pct": f"{100 * Decimal(count) / full_count:.6f}",
        "total_sales_million": f"{sales_total:.2f}",
        "sales_share_pct": f"{100 * sales_total / full_sales:.6f}" if full_sales else "",
        "median_sales_million": "",
        "top_decile_records": "",
        "top_decile_sales_million": "",
        "top_decile_sales_share_pct": "",
    }
    if status == "supported":
        top_count = (count + 9) // 10
        top_sales = sum(sorted(sales, reverse=True)[:top_count])
        summary.update(
            median_sales_million=f"{median(sales):.3f}",
            top_decile_records=top_count,
            top_decile_sales_million=f"{top_sales:.2f}",
            top_decile_sales_share_pct=f"{100 * top_sales / sales_total:.6f}" if sales_total else "",
        )
    return summary


def build_segments(training: list[GameRecord], *, allow_zero_sales: bool = False) -> list[dict]:
    records = []
    for row in training:
        sale = Decimal(row["total_sales"])
        if not sale.is_finite() or sale < 0:
            raise ValueError(f"Invalid total sales at source record {row['source_row']}.")
        records.append((row, sale))
    full_sales = sum(value for _, value in records)
    if not records or (full_sales <= 0 and not allow_zero_sales):
        raise ValueError("The training period must contain positive recorded total sales.")

    definitions = []
    cohorts = {label: [] for label in COHORTS}
    for item in records:
        year = int(item[0]["release_year"])
        if not TRAIN_YEARS[0] <= year <= TRAIN_YEARS[1]:
            raise ValueError(f"Unexpected training release year {year}.")
        cohorts[COHORTS[(year - TRAIN_YEARS[0]) // 4]].append(item)
    for label, group in cohorts.items():
        status = "supported" if len(group) >= MIN_RECORDS else "below_threshold"
        definitions.append(("release_cohort", label, status, 1, group))

    for dimension, field in CATEGORIES:
        categories = defaultdict(list)
        for item in records:
            categories[item[0][field].strip()].append(item)
        missing = categories.pop("", [])
        pooled = []
        pooled_labels = 0
        for label, group in sorted(categories.items()):
            if len(group) >= MIN_RECORDS:
                definitions.append((dimension, label, "supported", 1, group))
            else:
                pooled.extend(group)
                pooled_labels += 1
        if pooled:
            definitions.append((dimension, "", "pooled_low_count", pooled_labels, pooled))
        if missing:
            definitions.append((dimension, "", "missing", 0, missing))

    return [summarize_segment(*definition, len(records), full_sales) for definition in definitions]


def plot_cohorts(rows: list[dict], output: Path) -> None:
    cohorts = [row for row in rows if row["dimension"] == "release_cohort"]
    figure = Figure(figsize=(10, 4.65), facecolor="white")
    left, right = figure.subplots(1, 2, sharey=True)
    figure.subplots_adjust(left=0.22, right=0.95, bottom=0.20, top=0.72, wspace=0.23)
    positions = list(range(len(cohorts)))
    labels = [f"{row['group']}\n{row['records']:,} records" for row in cohorts]
    figure.text(0.075, 0.92, "Global sales by release cohort", weight="bold", size=21, color="#152932")
    figure.text(
        0.075, 0.855, "Recorded cumulative sales for games released in the training period",
        size=10.5, color="#435962",
    )
    panels = (
        (left, "median_sales_million", "Median per record", "Million copies", "#00746d", 3),
        (right, "top_decile_sales_share_pct", "Sales share of highest-selling ~10%", "Share of cohort sales", "#5b4d90", 1),
    )
    for axis, field, title, x_label, color, digits in panels:
        axis.set_title(title, loc="left", fontsize=12, color="#152932", pad=12)
        axis.set_xlabel(x_label, fontsize=10, color="#435962", labelpad=8)
        axis.set_axisbelow(True)
        axis.grid(axis="x", color="#e1e9e9", linewidth=0.8)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.spines["bottom"].set_color("#bac9ce")
        axis.tick_params(length=0, labelcolor="#435962", pad=5)
        values = [float(row[field]) if row[field] else 0 for row in cohorts]
        extent = max(values, default=0) or 1
        axis.set_xlim(0, extent * 1.25)
        axis.barh(positions, values, height=0.56, color=color)
        for index, (value, row) in enumerate(zip(values, cohorts, strict=True)):
            label = f"{value:.{digits}f}" if row[field] else "n/a"
            if field == "top_decile_sales_share_pct" and row[field]:
                label += "%"
            axis.text(value + extent * 0.025, index, label, va="center", color=color, fontsize=10)
    left.set_yticks(positions, labels)
    left.invert_yaxis()
    right.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    figure.text(
        0.075, 0.07, "Source: R06 main sample. Counts include observed zeros. Each segment is a group of release years.",
        size=9, color="#50656d",
    )
    figure.savefig(output, dpi=180)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    try:
        training, version = load_training_records(args.input_dir)
        segments = build_segments(training)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        plot_cohorts(segments, args.output_dir / "global_sales_cohorts.png")
        with (args.output_dir / "global_sales_segments.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(segments[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(segments)
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Global sales segments failed: {error}\n")
    print(json.dumps({
        "dataset_version": version, "training_records": len(training), "minimum_records": MIN_RECORDS,
        "segment_rows": len(segments),
    }, indent=2))


if __name__ == "__main__":
    main()
