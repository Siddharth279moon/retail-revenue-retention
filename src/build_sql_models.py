"""Apply version-controlled core views in one transaction."""

import json
from pathlib import Path

from load_raw import connection


def build():
    manifest = json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))
    workbooks = [entry for entry in manifest["files"] if entry["name"].endswith(".xlsx")]
    if len(workbooks) != 1:
        raise RuntimeError("Expected one configured source workbook")
    source_sha = workbooks[0]["sha256"]
    files = sorted(Path("sql/transformations").glob("[0-9][0-9]_*.sql"))
    if not files or source_sha not in files[0].read_text(encoding="utf-8"):
        raise RuntimeError("Canonical SQL must name the manifest's active workbook SHA-256")
    with connection() as database, database.cursor() as cursor:
        cursor.execute("SELECT source_rows FROM raw.source_loads WHERE workbook_sha256 = %s", (source_sha,))
        if cursor.fetchone() is None:
            raise RuntimeError("Configured source workbook has no completed raw load")
        for path in files:
            cursor.execute(path.read_text(encoding="utf-8"))
            print(f"Applied {path}")
    print("Core views committed")


if __name__ == "__main__":
    build()
