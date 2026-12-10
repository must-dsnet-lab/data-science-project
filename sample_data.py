"""Read the R06 main sample after verifying its recorded fingerprint."""

import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT / "data" / "processed-rebuild"
TRAIN_YEARS = (2000, 2015)
GameRecord = dict[str, str]


def load_main_records(input_dir: Path) -> tuple[list[GameRecord], dict]:
    manifest = json.loads((input_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    main_csv = (input_dir / "games_main.csv").read_bytes()
    if hashlib.sha256(main_csv).hexdigest() != manifest["artifacts_sha256"]["games_main.csv"]:
        raise ValueError("games_main.csv does not match the SHA-256 in the dataset manifest.")

    rows = csv.DictReader(io.StringIO(main_csv.decode("utf-8"), newline=""))
    return list(rows), manifest
