"""Read the R06 main sample and share conventions for its modeling reports."""

import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
INPUT_DIR = ROOT / "data" / "processed-rebuild"
TRAIN_YEARS = (2000, 2015)
GameRecord = dict[str, str]


def load_main_records(input_dir: Path) -> tuple[list[GameRecord], dict]:
    return load_sample_records(input_dir, "games_main.csv")


def load_sample_records(input_dir: Path, filename: str) -> tuple[list[GameRecord], dict]:
    manifest = json.loads((input_dir / "dataset_manifest.json").read_text(encoding="utf-8"))
    data = (input_dir / filename).read_bytes()
    if hashlib.sha256(data).hexdigest() != manifest["artifacts_sha256"][filename]:
        raise ValueError(f"{filename} does not match the SHA-256 in the dataset manifest.")

    rows = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    return list(rows), manifest


def observed_target_records(records: list[GameRecord], target: str) -> list[GameRecord]:
    # R06 leaves missing or invalid values blank and preserves observed zeros.
    return [row for row in records if row[target] != ""]


def record_ids_sha256(records: list[GameRecord]) -> str:
    ids = sorted(row["record_id"] for row in records)
    encoded = "".join(f"{record_id}\n" for record_id in ids).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def write_json_report(output: Path, report: dict) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as directory:
        staged = Path(directory) / output.name
        staged.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        staged.replace(output)
