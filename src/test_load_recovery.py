"""Induce a failed load in an isolated schema and verify rollback."""

import psycopg

from load_raw import connection, load, source_contract


def verify_failure_rollback():
    _, workbook_sha, _ = source_contract()
    with connection() as database, database.cursor() as cursor:
        cursor.execute("SELECT to_regclass('raw_test.invoice_lines')")
        if cursor.fetchone()[0] is not None:
            cursor.execute("SELECT count(*) FROM raw_test.invoice_lines")
            if cursor.fetchone()[0]:
                raise RuntimeError("Isolated test schema contains rows; inspect before failure test")
    try:
        load(fail_after=10, schema="raw_test")
    except RuntimeError as exc:
        if str(exc) != "Induced failure for rollback verification":
            raise
    else:
        raise RuntimeError("Induced failure did not occur")
    with connection() as database, database.cursor() as cursor:
        cursor.execute("SELECT to_regclass('raw_test.invoice_lines'), to_regclass('raw_test.source_loads')")
        lines_table, manifest_table = cursor.fetchone()
        if lines_table is not None:
            cursor.execute("SELECT count(*) FROM raw_test.invoice_lines WHERE workbook_sha256 = %s", (workbook_sha,))
            if cursor.fetchone()[0]:
                raise RuntimeError("Failed test load left raw rows")
        if manifest_table is not None:
            cursor.execute("SELECT count(*) FROM raw_test.source_loads WHERE workbook_sha256 = %s", (workbook_sha,))
            if cursor.fetchone()[0]:
                raise RuntimeError("Failed test load left a completed manifest")
    print("Induced failure rolled back: zero test rows and zero completed test manifests")


if __name__ == "__main__":
    verify_failure_rollback()
