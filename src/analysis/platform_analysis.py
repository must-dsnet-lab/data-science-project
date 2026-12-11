"""Filter verified historical sales records for the dashboard's exploration views."""

from collections.abc import Collection
from decimal import Decimal
from pathlib import Path
from statistics import median

from src.analysis.analyze_global_sales import summarize_sales
from src.analysis.analyze_global_segments import CATEGORIES, build_segments
from src.data.sample_data import INPUT_DIR, TRAIN_YEARS, GameRecord, load_main_records, load_sample_records


def load_analysis_data(input_dir: Path = INPUT_DIR) -> tuple[list[GameRecord], list[GameRecord]]:
    """Return the audited Raw records and the main sample within the training window."""
    audited, audit_manifest = load_sample_records(input_dir, "games_audited.csv")
    main, main_manifest = load_main_records(input_dir)
    if audit_manifest != main_manifest:
        raise ValueError("The sample manifest changed while loading the exploration data.")
    return audited, filter_records(main, TRAIN_YEARS)


def filter_records(
    records: list[GameRecord],
    years: tuple[int, int],
    platforms: Collection[str] = (),
    genres: Collection[str] = (),
    *,
    include_unknown_year: bool = False,
) -> list[GameRecord]:
    """Apply inclusive dates and exact platform and genre selections."""
    start, end = years
    selected = []
    for row in records:
        if platforms and row["console_key"] not in platforms:
            continue
        if genres and row["genre"] not in genres:
            continue
        year = row["release_year"]
        year_matches = start <= int(year) <= end if year else include_unknown_year
        if year_matches:
            selected.append(row)
    return selected


def global_overview(rows: list[GameRecord]) -> dict:
    """Summarize recorded global sales, including zeros, using R07's top-decile rule."""
    overview = {
        "records": len(rows),
        "title_groups": len({row["title_group"] for row in rows}),
        "total_sales_million": "0.00",
        "median_sales_million": "0.00" if rows else "",
        "top_decile_sales_share_pct": "",
    }
    sales = []
    for row in rows:
        sale = Decimal(row["total_sales"])
        if not sale.is_finite() or sale < 0:
            raise ValueError(f"Invalid total sales at source record {row['source_row']}.")
        sales.append(sale)
    if any(sales):
        _, summary = summarize_sales(sales)
        for field in ("total_sales_million", "top_decile_sales_share_pct"):
            overview[field] = summary[field]
        overview["median_sales_million"] = str(median(sales))
    return overview


def global_breakdown(rows: list[GameRecord], dimension: str) -> list[dict]:
    """Return the requested R14 dimension for the current training-record slice."""
    fields = dict(CATEGORIES)
    if dimension != "release_cohort" and dimension not in fields:
        raise ValueError(f"Unsupported global sales dimension: {dimension}.")
    if not rows:
        return []
    return [row for row in build_segments(rows, allow_zero_sales=True) if row["dimension"] == dimension]
