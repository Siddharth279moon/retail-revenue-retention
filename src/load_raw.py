"""Load every verified workbook row into PostgreSQL without cleaning it."""

import argparse
import hashlib
import json
import uuid
from datetime import date, datetime
from pathlib import Path

import psycopg
from openpyxl import load_workbook

from audit_workbook import decimal_value, identifier
from download_data import MANIFEST, RAW, sha256

DDL = Path("sql/raw_schema.sql")
FIELDS = ("Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country")


def read_local_env(path=Path(".env")):
    if not path.exists():
        raise RuntimeError("Local .env is missing; use .env.example as a template")
    config = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator:
            raise ValueError(f"Invalid .env entry for {key!r}")
        config[key.strip()] = value.strip()
    return config


def source_values(row):
    return [{"type": "datetime", "value": value.isoformat(sep=" ")}
            if isinstance(value, datetime) else
            {"type": "date", "value": value.isoformat()}
            if isinstance(value, date) else
            {"type": type(value).__name__, "value": str(value) if value is not None else None}
            for value in row]


def fingerprint(row):
    return hashlib.sha256(json.dumps(source_values(row), ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def source_row_id(workbook_sha, sheet, excel_row, row_fingerprint):
    identity = json.dumps([workbook_sha, sheet, excel_row, row_fingerprint], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def parse_row(workbook_sha, batch_id, sheet, row_number, row):
    if len(row) != len(FIELDS):
        raise ValueError(f"Wrong column count at {sheet}:{row_number}")
    date_value = row[4]
    if date_value is not None and not isinstance(date_value, datetime):
        raise ValueError(f"Unparseable invoice timestamp at {sheet}:{row_number}")
    quantity = decimal_value(row[3])
    price = decimal_value(row[5])
    if (row[3] is not None and quantity is None) or (row[5] is not None and price is None):
        raise ValueError(f"Unparseable numeric value at {sheet}:{row_number}")
    row_fingerprint = fingerprint(row)
    return (source_row_id(workbook_sha, sheet, row_number, row_fingerprint), workbook_sha,
            batch_id, sheet, row_number, row_fingerprint,
            json.dumps(source_values(row), ensure_ascii=False, separators=(",", ":")),
            identifier(row[0]), identifier(row[1]), str(row[2]) if row[2] is not None else None,
            quantity, date_value, price, identifier(row[6]), str(row[7]) if row[7] is not None else None)


def source_contract():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = [item for item in manifest["files"] if item["name"].lower().endswith(".xlsx")]
    if len(files) != 1:
        raise RuntimeError("Expected one XLSX workbook in source manifest")
    item = files[0]
    workbook = RAW / item["name"]
    if workbook.stat().st_size != item["bytes"] or sha256(workbook) != item["sha256"]:
        raise RuntimeError("Workbook checksum or size differs from source manifest")
    audit = json.loads(Path("reports/audit_summary.json").read_text(encoding="utf-8"))
    if audit["source_sha256"] != item["sha256"]:
        raise RuntimeError("Audit summary belongs to a different workbook")
    expected = {name: sheet["rows"] for name, sheet in audit["sheets"].items()}
    return workbook, item["sha256"], expected


def connection():
    settings = read_local_env()
    return psycopg.connect(host=settings["POSTGRES_HOST"], port=settings["POSTGRES_PORT"],
                           dbname=settings["POSTGRES_DB"], user=settings["POSTGRES_USER"],
                           password=settings["POSTGRES_PASSWORD"], connect_timeout=10)


def inspect_existing(cursor, workbook_sha, expected, schema="raw"):
    cursor.execute(f"SELECT batch_id, source_rows, sheet_counts FROM {schema}.source_loads WHERE workbook_sha256 = %s", (workbook_sha,))
    record = cursor.fetchone()
    cursor.execute(f"SELECT sheet_name, count(*) FROM {schema}.invoice_lines WHERE workbook_sha256 = %s GROUP BY sheet_name", (workbook_sha,))
    actual = dict(cursor.fetchall())
    if record is None and actual:
        raise RuntimeError("Raw rows exist without a completed load manifest")
    if record is None:
        return False
    if record[1] != sum(expected.values()) or record[2] != expected or actual != expected:
        raise RuntimeError(f"Existing load is inconsistent: expected {expected}, observed {actual}")
    return True


def load(fail_after=None, schema="raw"):
    if schema not in ("raw", "raw_test"):
        raise ValueError("Unsupported schema")
    workbook, workbook_sha, expected = source_contract()
    with connection() as database:
        with database.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (workbook_sha,))
            ddl = DDL.read_text(encoding="utf-8")
            if schema == "raw_test":
                ddl = ddl.replace("SCHEMA IF NOT EXISTS raw", "SCHEMA IF NOT EXISTS raw_test").replace("raw.", "raw_test.")
            cursor.execute(ddl)
            if inspect_existing(cursor, workbook_sha, expected, schema):
                print("Verified existing complete load; no rows inserted")
                return "reused"
            batch_id = uuid.uuid4()
            cursor.execute(f"INSERT INTO {schema}.source_loads (workbook_sha256, workbook_name, batch_id, source_rows, sheet_counts) VALUES (%s, %s, %s, %s, %s::jsonb)",
                           (workbook_sha, workbook.name, batch_id, sum(expected.values()), json.dumps(expected)))
            book = load_workbook(workbook, read_only=True, data_only=True)
            observed = {}
            try:
                with cursor.copy(f"COPY {schema}.invoice_lines (source_row_id, workbook_sha256, batch_id, sheet_name, excel_row_number, source_fingerprint, source_values, invoice, stock_code, description, quantity, invoice_date, price, customer_id, country) FROM STDIN") as copy:
                    for sheet in book:
                        iterator = sheet.iter_rows(values_only=True)
                        headers = next(iterator)
                        if tuple(headers) != FIELDS:
                            raise RuntimeError(f"Unexpected source columns in {sheet.title}: {headers}")
                        count = 0
                        for row_number, row in enumerate(iterator, start=2):
                            if not any(value is not None for value in row):
                                continue
                            copy.write_row(parse_row(workbook_sha, batch_id, sheet.title, row_number, row))
                            count += 1
                            if fail_after is not None and sum(observed.values()) + count >= fail_after:
                                raise RuntimeError("Induced failure for rollback verification")
                        observed[sheet.title] = count
                if observed != expected:
                    raise RuntimeError(f"Source row counts differ from audited counts: {observed} versus {expected}")
            finally:
                book.close()
            print(f"Committed batch {batch_id}: {sum(observed.values()):,} rows")
            return "loaded"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fail-after", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--test-schema", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    load(args.fail_after, "raw_test" if args.test_schema else "raw")
