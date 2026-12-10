"""Summarize the concentration of recorded global sales in the training period."""

import argparse
import csv
import hashlib
import io
import json
from decimal import Decimal, InvalidOperation
from itertools import accumulate
from pathlib import Path
from statistics import median

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT / "data" / "processed-rebuild"
OUTPUT_DIR = ROOT / "reports" / "r07_global_sales"
YEAR_START, YEAR_END = 2000, 2015


def load_training_records(input_dir: Path) -> tuple[list[dict[str, str]], str]:
    manifest = json.loads((input_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    main_csv = (input_dir / "games_main.csv").read_bytes()
    if hashlib.sha256(main_csv).hexdigest() != manifest["artifacts_sha256"]["games_main.csv"]:
        raise ValueError("games_main.csv does not match the SHA-256 in the dataset manifest.")

    rows = csv.DictReader(io.StringIO(main_csv.decode("utf-8"), newline=""))
    training = [row for row in rows if YEAR_START <= int(row["release_year"]) <= YEAR_END]
    return training, manifest["dataset_version"]


def load_training_sales(input_dir: Path) -> tuple[list[Decimal], str]:
    training, version = load_training_records(input_dir)
    sales = []
    for row in training:
        value = Decimal(row["total_sales"])
        if not value.is_finite() or value < 0:
            raise ValueError(f"Invalid total sales at source record {row['source_row']}.")
        sales.append(value)
    return sales, version


def summarize_sales(sales: list[Decimal]) -> tuple[list[dict], dict]:
    ordered = sorted(sales)
    count = len(ordered)
    cumulative = [Decimal(0), *accumulate(ordered)]
    total = cumulative[-1]
    if total <= 0:
        raise ValueError("The training period must contain positive recorded total sales.")

    points = []
    for percentile in range(0, 101, 5):
        records = count * percentile // 100
        points.append(
            {
                "nominal_percentile": percentile,
                "cumulative_records": records,
                "record_share_pct": f"{Decimal(100) * records / count:.6f}",
                "cumulative_sales_million": f"{cumulative[records]:.2f}",
                "sales_share_pct": f"{Decimal(100) * cumulative[records] / total:.6f}",
            }
        )

    bottom_count = count * 90 // 100
    top_count = count - bottom_count
    top_sales = total - cumulative[bottom_count]
    summary = {
        "records": count,
        "zero_sales_records": sales.count(Decimal(0)),
        "total_sales_million": f"{total:.2f}",
        "median_sales_million": f"{median(ordered):.2f}",
        "top_decile_records": top_count,
        "top_decile_sales_million": f"{top_sales:.2f}",
        "top_decile_sales_share_pct": f"{Decimal(100) * top_sales / total:.2f}",
    }
    return points, summary


def render_curve(points: list[dict], summary: dict) -> bytes:
    figure = Figure(figsize=(8.7, 5.6), facecolor="white")
    FigureCanvasAgg(figure)
    ax = figure.subplots()
    figure.subplots_adjust(left=0.12, bottom=0.22, right=0.94, top=0.79)
    figure.text(0.12, 0.93, "Recorded global sales were concentrated",
                fontsize=21, weight="bold", color="#14282b")
    figure.text(0.12, 0.87,
                f"{YEAR_START}–{YEAR_END} releases with observed sales, n = {summary['records']:,} game–platform records",
                fontsize=10.5, color="#456166")

    x = [float(point["record_share_pct"]) for point in points]
    y = [float(point["sales_share_pct"]) for point in points]
    color = "#086b70"
    ax.plot([0, 100], [0, 100], linestyle="--", color="#78888a", linewidth=1.2, label="Equal sales per record")
    ax.fill_between(x, y, x, color="#d8efed", alpha=0.75)
    ax.plot(x, y, color=color, linewidth=2.5, label="Observed sales")

    cutoff = next(point for point in points if point["nominal_percentile"] == 90)
    cutoff_x, cutoff_y = float(cutoff["record_share_pct"]), float(cutoff["sales_share_pct"])
    ax.vlines(cutoff_x, 0, cutoff_y, colors=color, linewidth=1, linestyles=":")
    ax.scatter([cutoff_x], [cutoff_y], s=42, color=color, edgecolor="white", zorder=4)
    ax.annotate(
        f"Bottom ~90%: {cutoff_y:.2f}% of sales\nTop ~10%: {summary['top_decile_sales_share_pct']}% of sales",
        xy=(cutoff_x, cutoff_y), xytext=(53, 66), fontsize=10.5, color="#124e51",
        bbox={"boxstyle": "round,pad=0.38", "fc": "white", "ec": "#a8ccca"},
        arrowprops={"arrowstyle": "-", "color": color, "linewidth": 1.1, "shrinkA": 5, "shrinkB": 4},
    )

    ax.set(xlim=(0, 100), ylim=(0, 100),
           xlabel="Cumulative share of records, ordered from lowest to highest sales",
           ylabel="Cumulative share of global sales")
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dce5e6", linewidth=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    figure.text(0.12, 0.07, "Source: R06 rebuilt main sample. Counts include recorded zeros.",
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
        sales, version = load_training_sales(args.input_dir)
        points, summary = summarize_sales(sales)
        figure = render_curve(points, summary)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        with (args.output_dir / "global_sales_curve.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(points[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(points)
        (args.output_dir / "global_sales_concentration.png").write_bytes(figure)
    except (OSError, ValueError, KeyError, InvalidOperation) as error:
        parser.exit(1, f"Global sales analysis failed: {error}\n")
    print(json.dumps({"dataset_version": version, "release_years": [YEAR_START, YEAR_END], **summary}, indent=2))


if __name__ == "__main__":
    main()
