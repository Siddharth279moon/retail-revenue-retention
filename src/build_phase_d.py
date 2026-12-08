"""Build governed historical snapshots, outcomes, and a local model export."""

import argparse
import csv
import hashlib
import json
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from load_raw import connection


CONFIG = Path("config/phase_d_splits_v1.json")
SQL_DIR = Path("sql/prediction")
EXPORT = Path("data/processed/phase_d_model_export.csv")
MANIFEST = Path("reports/phase_d_manifest.json")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scoring_dates(config):
    dates = []
    for key, split in (("train_months", "train"), ("validation_months", "validation"),
                       ("test_months", "test")):
        for value in config[key]:
            dates.append((datetime.fromisoformat(value + "T" + config["scoring_time"]), split))
    if len(dates) != len(set(value for value, _ in dates)):
        raise ValueError("Repeated scoring date in split configuration")
    if any(value.day != 1 or value.time() != datetime.min.time() for value, _ in dates):
        raise ValueError("Scoring dates must be first-of-month midnight timestamps")
    return sorted(dates)


def validate_coverage(dates, source_first, source_last):
    first_at = dates[0][0]
    last_at = dates[-1][0]
    if first_at - timedelta(days=90) < source_first:
        raise ValueError("First 90-day lookback precedes observed source")
    if last_at + timedelta(days=60) > source_last:
        raise ValueError("Final outcome window lacks complete follow-up")
    by_split = {split: [date for date, name in dates if name == split]
                for split in ("train", "validation", "test")}
    if not (max(by_split["train"]) + timedelta(days=60) <= min(by_split["validation"])
            and max(by_split["validation"]) + timedelta(days=60) <= min(by_split["test"])):
        raise ValueError("Outcome windows cross a later split boundary")
    for month in by_split["train"]:
        if month < datetime(2010, 4, 1) or month > datetime(2011, 3, 1):
            raise ValueError("Unexpected training month")


def serial(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def run(check_stable=False):
    prior_export_sha = None
    if check_stable:
        if not MANIFEST.exists():
            raise RuntimeError("No prior Phase D manifest to compare; run the ordinary build first")
        prior_export_sha = json.loads(MANIFEST.read_text(encoding="utf-8"))["export_sha256"]
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    dates = scoring_dates(config)
    sql_files = [SQL_DIR / f"{index:02d}_{name}.sql" for index, name in
                 ((1, "schema"), (2, "governed_sources"), (3, "snapshot_features"),
                  (4, "outcomes"))]
    with connection() as database, database.cursor() as cursor:
        cursor.execute("SELECT min(invoice_date), max(invoice_date) FROM core.canonical_source")
        source_first, source_last = cursor.fetchone()
        validate_coverage(dates, source_first, source_last)
        cursor.execute(sql_files[0].read_text(encoding="utf-8"))
        cursor.execute("DELETE FROM prediction.scoring_dates")
        cursor.executemany("INSERT INTO prediction.scoring_dates VALUES (%s, %s, %s)",
                           [(date, split, config["version"]) for date, split in dates])
        for path in sql_files[1:]:
            print(f"Building {path.name}", flush=True)
            cursor.execute(path.read_text(encoding="utf-8"))
        cursor.execute("SELECT count(*) FROM prediction.snapshot_features")
        feature_rows = cursor.fetchone()[0]
        cursor.execute("SELECT count(*) FROM prediction.observed_outcomes")
        if cursor.fetchone()[0] != feature_rows:
            raise RuntimeError("Feature and outcome row counts differ")
        database.commit()

    EXPORT.parent.mkdir(parents=True, exist_ok=True)
    with connection() as database, database.cursor() as cursor:
        cursor.execute((SQL_DIR / "05_model_export.sql").read_text(encoding="utf-8"))
        columns = [column.name for column in cursor.description]
        row_count = 0
        with EXPORT.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns)
            while batch := cursor.fetchmany(5000):
                writer.writerows([[serial(value) for value in row] for row in batch])
                row_count += len(batch)
    if row_count != feature_rows:
        raise RuntimeError("Model export row count differs from feature table")
    export_sha = digest(EXPORT)
    if check_stable and export_sha != prior_export_sha:
        raise RuntimeError(f"Rerun export fingerprint changed: prior {prior_export_sha}, current {export_sha}")

    source = json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))
    workbook_sha = next(item["sha256"] for item in source["files"] if item["name"].endswith(".xlsx"))
    paths = [CONFIG, Path("docs/source_selection.md"), Path("docs/classification_rules.md"),
             Path("src/build_phase_d.py"),
             Path("docs/feature_dictionary.md"), *sql_files, SQL_DIR / "05_model_export.sql"]
    manifest = {
        "config_version": config["version"], "workbook_sha256": workbook_sha,
        "canonical_first_at": source_first.isoformat(sep=" "),
        "canonical_last_at": source_last.isoformat(sep=" "),
        "scoring_dates": [{"at": at.isoformat(sep=" "), "split": split} for at, split in dates],
        "input_file_sha256": {path.as_posix(): digest(path) for path in paths},
        "export_path": EXPORT.as_posix(), "export_rows": row_count,
        "export_sha256": export_sha, "export_columns": columns,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Built {feature_rows} snapshots; local export SHA-256 {manifest['export_sha256']}")
    if check_stable:
        print("Stable rerun: export SHA-256 matches prior manifest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-stable", action="store_true",
                        help="Require the output SHA-256 to match the prior manifest")
    run(check_stable=parser.parse_args().check_stable)
