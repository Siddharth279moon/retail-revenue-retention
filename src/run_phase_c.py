"""Run version-controlled business SQL and export small, exact CSV tables."""

import csv
import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from load_raw import connection

QUERY_DIR = Path("sql/analysis")
OUTPUT_DIR = Path("reports/tables")


def serialize(value):
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def run():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    workbook_sha = next(item["sha256"] for item in json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))["files"] if item["name"].endswith(".xlsx"))
    manifest = {"active_workbook_sha256": workbook_sha, "outputs": []}
    files = sorted(QUERY_DIR.glob("*.sql"))
    if not files:
        raise RuntimeError("No Phase C SQL files found")
    with connection() as database, database.cursor() as cursor:
        for path in files:
            sql_text = path.read_text(encoding="utf-8")
            cursor.execute(sql_text)
            headers = [column.name for column in cursor.description]
            rows = cursor.fetchall()
            output = OUTPUT_DIR / f"{path.stem}.csv"
            with output.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(headers)
                writer.writerows([[serialize(value) for value in row] for row in rows])
            manifest["outputs"].append({"query": path.as_posix(), "query_sha256": hashlib.sha256(sql_text.encode("utf-8")).hexdigest(),
                                        "csv": output.as_posix(), "rows": len(rows), "columns": headers})
            print(f"{path.name}: {len(rows)} rows")
    (OUTPUT_DIR / "query_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
