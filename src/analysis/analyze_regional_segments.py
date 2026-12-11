"""Compare R08 regional sales shares within genres and release platforms."""

import argparse
import csv
import io
from collections import defaultdict
from decimal import InvalidOperation
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from src.analysis.analyze_regional_sales import (
    INPUT_DIR, REGIONS, ROOT, YEAR_END, YEAR_START, load_training_records, summarize_regions,
)
from src.data.sample_data import GameRecord

OUTPUT_DIR = ROOT / "reports" / "eda_regional_segments"
MIN_COMPARABLE_RECORDS = 30
SEGMENT_FIELDS = {
    "genre": ("genre",),
    "platform": ("console_key",),
    "platform_genre": ("console_key", "genre"),
}
SUMMARY_FIELDS = (
    "region", "training_records", "comparable_records", "coverage_pct",
    "enough_comparable_records", "region_sales_million", "four_region_sales_million",
    "equal_record_share_pct", "pooled_sales_share_pct",
)


def summarize_segments(records: list[GameRecord], group_fields: tuple[str, ...]) -> list[dict]:
    groups = defaultdict(list)
    for row in records:
        groups[tuple(row[field] for field in group_fields)].append(row)

    result = []
    for values, group in sorted(groups.items()):
        group_key = dict(zip(group_fields, values, strict=True))
        if any(row["regional_status"] == "comparable" for row in group):
            shares = summarize_regions(group, " / ".join(values))
        else:
            shares = [{
                "region": region,
                "training_records": len(group),
                "comparable_records": 0,
                "coverage_pct": "0.000000",
                "region_sales_million": "0.00",
                "four_region_sales_million": "0.00",
                "equal_record_share_pct": "",
                "pooled_sales_share_pct": "",
            } for region in REGIONS.values()]
        for row in shares:
            row = {field: value for field, value in row.items() if field != "scope"}
            row["enough_comparable_records"] = row["comparable_records"] >= MIN_COMPARABLE_RECORDS
            result.append({**group_key, **row})
    return result


def plot_share_comparison(axis, rows: list[dict], field: str, region: str, title: str):
    supported = [row for row in rows if row["region"] == region and row["enough_comparable_records"]]
    supported.sort(key=lambda row: float(row["equal_record_share_pct"]))
    counts = [row["comparable_records"] for row in supported]
    names = [row[field].upper() if field == "console_key" else row[field] for row in supported]
    equal = [float(row["equal_record_share_pct"]) for row in supported]
    pooled = [float(row["pooled_sales_share_pct"]) for row in supported]
    positions = list(range(len(supported)))

    axis.hlines(positions, equal, pooled, color="#a5b6bb", linewidth=2, zorder=2)
    equal_points = axis.scatter(equal, positions, s=55, color="#176b74",
                                label="Equal weight per record", zorder=3)
    pooled_points = axis.scatter(pooled, positions, s=55, facecolor="white",
                                 edgecolor="#ad5428", linewidth=1.75,
                                 label="Pooled sales", zorder=4)
    axis.set_yticks(positions, [f"{name}  ({count:,})" for name, count in zip(names, counts, strict=True)])
    axis.set_title(title, fontsize=13.5, loc="left", weight="bold", pad=12, color="#14282b")
    axis.set_xlim(0, max([50, *equal, *pooled]) + 2)
    axis.set_xlabel("Share of the four-region total", labelpad=9, color="#456166")
    axis.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axis.set_axisbelow(True)
    axis.grid(axis="x", color="#dce5e6", linewidth=0.8)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.spines["bottom"].set_color("#9bb1b5")
    axis.tick_params(axis="both", length=0, colors="#34535a")
    if not supported:
        axis.text(0.5, 0.5, "No group meets the record threshold",
                  ha="center", va="center", transform=axis.transAxes)
    return equal_points, pooled_points


def render_segment_shares(by_genre: list[dict], by_platform: list[dict]) -> bytes:
    figure = Figure(figsize=(12.8, 7), facecolor="white")
    FigureCanvasAgg(figure)
    genre_axis, platform_axis = figure.subplots(ncols=2)
    figure.subplots_adjust(left=0.17, right=0.96, bottom=0.18, top=0.77, wspace=0.45)
    figure.text(0.07, 0.93, "Regional sales shares by genre and platform",
                fontsize=22, weight="bold", color="#14282b")
    figure.text(0.07, 0.872,
                f"{YEAR_START}–{YEAR_END} releases · Groups with at least {MIN_COMPARABLE_RECORDS} comparable records",
                fontsize=11, color="#456166")
    handles = plot_share_comparison(genre_axis, by_genre, "genre", "Japan", "Japan’s share by genre")
    plot_share_comparison(platform_axis, by_platform, "console_key", "PAL", "PAL’s share by platform")
    figure.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.065, 0.073),
                  ncols=2, frameon=False, fontsize=10)
    figure.text(0.07, 0.045, "Parentheses show comparable record counts. Source: R06 rebuilt main sample.",
                fontsize=9, color="#52676b")
    image = io.BytesIO()
    figure.savefig(image, format="png", dpi=180)
    return image.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    try:
        training, version = load_training_records(args.input_dir)
        if not training:
            raise ValueError("The training period contains no records.")
        segments = {name: summarize_segments(training, fields) for name, fields in SEGMENT_FIELDS.items()}
        image = render_segment_shares(segments["genre"], segments["platform"])
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, rows in segments.items():
            output = args.output_dir / f"regional_shares_by_{name}.csv"
            with output.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=(*SEGMENT_FIELDS[name], *SUMMARY_FIELDS),
                                        lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        (args.output_dir / "regional_segment_shares.png").write_bytes(image)
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Regional segments failed: {error}\n")
    print(f"{version}: {len(training):,} training records, {YEAR_START}–{YEAR_END}.")
    for name, rows in segments.items():
        group_count = len(rows) // len(REGIONS)
        supported = sum(row["enough_comparable_records"] for row in rows) // len(REGIONS)
        print(f"{name}: {supported} of {group_count} groups meet the comparable-record threshold.")
    print(f"Reports: {args.output_dir}")


if __name__ == "__main__":
    main()
