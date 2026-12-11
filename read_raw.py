from pathlib import Path

import pandas as pd

project_dir = Path(__file__).resolve().parent
raw_csv = project_dir / "data" / "raw" / "Video Games Sales (1980-2024) - Raw.csv"

games = pd.read_csv(raw_csv, dtype=str, keep_default_na=False)
rows, columns = games.shape

print(f"Raw CSV: {raw_csv}")
print(f"Rows: {rows:,}, Columns: {columns}")
print(games[["title", "console", "jp_sales"]].head(2).to_string(index=False))
