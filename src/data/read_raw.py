"""Preview the original sales data without transforming it."""

import pandas as pd

from src.data.compare_sources import RAW_CSV


def main() -> None:
    games = pd.read_csv(RAW_CSV, dtype=str, keep_default_na=False)
    rows, columns = games.shape

    print(f"Raw CSV: {RAW_CSV}")
    print(f"Rows: {rows:,}, Columns: {columns}")
    print(games[["title", "console", "jp_sales"]].head(2).to_string(index=False))


if __name__ == "__main__":
    main()
