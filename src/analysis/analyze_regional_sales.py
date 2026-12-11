"""Compare regional shares using equal record weights and pooled sales."""

import argparse
import csv
import io
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from src.analysis.analyze_global_sales import INPUT_DIR, ROOT, YEAR_END, YEAR_START, load_training_records

OUTPUT_DIR = ROOT / "reports" / "r08_regional_sales"
REGIONS = {
    "na_sales": "North America",
    "jp_sales": "Japan",
    "pal_sales": "PAL",
    "other_sales": "Other",
}


def summarize_regions(records: list[dict[str, str]], scope: str) -> list[dict]:
    comparable = [row for row in records if row["regional_status"] == "comparable"]
    if not comparable:
        raise ValueError(f"{scope} has no comparable four-region records.")

    sales_by_region = dict.fromkeys(REGIONS, Decimal(0))
    share_sums = dict.fromkeys(REGIONS, Decimal(0))
    for row in comparable:
        regional = {field: Decimal(row[field]) for field in REGIONS}
        if any(not value.is_finite() or value < 0 for value in regional.values()):
            raise ValueError(f"Invalid regional sales in comparable record {row['record_id']}.")
        row_total = sum(regional.values())
        if row_total <= 0:
            raise ValueError(f"Comparable record {row['record_id']} has a nonpositive four-region sum.")
        for field, value in regional.items():
            sales_by_region[field] += value
            share_sums[field] += value / row_total

    four_region_sales = sum(sales_by_region.values())
    return [
        {
            "scope": scope,
            "region": name,
            "training_records": len(records),
            "comparable_records": len(comparable),
            "coverage_pct": f"{Decimal(100) * len(comparable) / len(records):.6f}",
            "region_sales_million": f"{sales_by_region[field]:.2f}",
            "four_region_sales_million": f"{four_region_sales:.2f}",
            "equal_record_share_pct": f"{Decimal(100) * share_sums[field] / len(comparable):.6f}",
            "pooled_sales_share_pct": f"{Decimal(100) * sales_by_region[field] / four_region_sales:.6f}",
        }
        for field, name in REGIONS.items()
    ]


def render_region_shares(rows: list[dict]) -> bytes:
    figure = Figure(figsize=(9.4, 5.3), facecolor="white")
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    figure.subplots_adjust(left=0.20, bottom=0.21, right=0.94, top=0.72)
    figure.text(0.20, 0.93, "Regional sales shares by weighting method",
                fontsize=20, weight="bold", color="#14282b")
    total = rows[0]["training_records"]
    comparable = rows[0]["comparable_records"]
    figure.text(0.20, 0.87, f"{YEAR_START}–{YEAR_END} releases, {comparable:,} of {total:,} records comparable",
                fontsize=10.5, color="#456166")

    positions = list(range(len(rows)))
    equal = [float(row["equal_record_share_pct"]) for row in rows]
    pooled = [float(row["pooled_sales_share_pct"]) for row in rows]
    equal_bars = axis.barh([pos - 0.17 for pos in positions], equal, height=0.28,
                           label="Equal weight per record", color="#637d85")
    pooled_bars = axis.barh([pos + 0.17 for pos in positions], pooled, height=0.28,
                            label="Pooled sales", color="#086b70")
    axis.bar_label(equal_bars, fmt="%.1f%%", padding=4, fontsize=9, color="#263f44")
    axis.bar_label(pooled_bars, fmt="%.1f%%", padding=4, fontsize=9, color="#086164")

    axis.set_yticks(positions, [row["region"] for row in rows])
    axis.invert_yaxis()
    axis.set_xlim(0, max(*equal, *pooled) + 8)
    axis.set_xlabel("Share of sales across the four regions")
    axis.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axis.set_axisbelow(True)
    axis.grid(axis="x", color="#dce5e6", linewidth=0.8)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.tick_params(axis="y", length=0)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.02), ncols=2,
                frameon=False, borderaxespad=0, fontsize=9)
    figure.text(0.20, 0.07, "Source: R06 rebuilt main sample. Both methods use the same comparable records.",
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
        all_platforms = summarize_regions(training, "all_platforms")
        ps4 = summarize_regions([row for row in training if row["console_key"] == "ps4"], "ps4")
        figure = render_region_shares(all_platforms)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with (args.output_dir / "regional_sales_shares.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(all_platforms[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(all_platforms + ps4)
        (args.output_dir / "regional_sales_shares.png").write_bytes(figure)
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Regional sales analysis failed: {error}\n")
    print(json.dumps({"dataset_version": version, "release_years": [YEAR_START, YEAR_END],
                      "regional_shares": all_platforms + ps4}, indent=2))


if __name__ == "__main__":
    main()
