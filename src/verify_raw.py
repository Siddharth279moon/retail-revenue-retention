"""Reconcile PostgreSQL raw rows with the versioned source audit."""

import json
from decimal import Decimal
from pathlib import Path

from load_raw import connection, source_contract

REPORT = Path("reports/raw_load_reconciliation.md")


def verify():
    _, workbook_sha, expected = source_contract()
    audit = json.loads(Path("reports/audit_summary.json").read_text(encoding="utf-8"))
    with connection() as database, database.cursor() as cursor:
        cursor.execute("""
            SELECT current_user, inet_server_addr()::text, current_setting('listen_addresses'),
                   rolsuper, rolcreatedb, rolcreaterole
            FROM pg_roles WHERE rolname = current_user
        """)
        login, server_address, listen_addresses, superuser, can_create_db, can_create_role = cursor.fetchone()
        if login != "retail_revenue" or server_address.split("/")[0] != "127.0.0.1" or listen_addresses != "127.0.0.1" or any((superuser, can_create_db, can_create_role)):
            raise RuntimeError(f"Project configuration mismatch: login={login}, server_address={server_address}, listen_addresses={listen_addresses}, superuser={superuser}, createdb={can_create_db}, createrole={can_create_role}")
        cursor.execute("SELECT source_rows, sheet_counts FROM raw.source_loads WHERE workbook_sha256 = %s", (workbook_sha,))
        manifest = cursor.fetchone()
        if manifest is None:
            raise RuntimeError("No completed raw load manifest exists for this workbook")
        cursor.execute("""
            SELECT sheet_name, count(*), count(*) FILTER (WHERE customer_id IS NULL),
                   min(invoice_date), max(invoice_date),
                   count(*) FILTER (WHERE upper(left(invoice, 1)) = 'C'),
                   count(*) FILTER (WHERE quantity < 0),
                   count(*) FILTER (WHERE quantity < 0 AND upper(left(invoice, 1)) <> 'C'),
                   sum(quantity * price)
            FROM raw.invoice_lines WHERE workbook_sha256 = %s GROUP BY sheet_name
        """, (workbook_sha,))
        rows = cursor.fetchall()
        cursor.execute("""
            SELECT sheet_name, count(*) FILTER (WHERE n > 1), coalesce(sum(n - 1), 0)
            FROM (SELECT sheet_name, source_fingerprint, count(*) n
                  FROM raw.invoice_lines WHERE workbook_sha256 = %s
                  GROUP BY sheet_name, source_fingerprint) grouped GROUP BY sheet_name
        """, (workbook_sha,))
        duplicates = {name: (groups, excess) for name, groups, excess in cursor.fetchall()}
        cursor.execute("""
            WITH left_rows AS (
                SELECT source_fingerprint, count(*) n FROM raw.invoice_lines
                WHERE workbook_sha256 = %s AND sheet_name = 'Year 2009-2010'
                GROUP BY source_fingerprint
            ), right_rows AS (
                SELECT source_fingerprint, count(*) n FROM raw.invoice_lines
                WHERE workbook_sha256 = %s AND sheet_name = 'Year 2010-2011'
                GROUP BY source_fingerprint
            )
            SELECT count(*), coalesce(sum(least(l.n, r.n)), 0)
            FROM left_rows l JOIN right_rows r USING (source_fingerprint)
        """, (workbook_sha, workbook_sha))
        cross_groups, cross_matched = cursor.fetchone()
    lines = ["# Raw PostgreSQL load reconciliation", "", f"Workbook SHA-256: `{workbook_sha}`. The source audit and database use the same full-row value equivalence, while database source-row identity also includes sheet and Excel position.", "", f"Connection verified: `{login}` on `{server_address}`, server listen address `{listen_addresses}`. This login has no superuser, database creation, or role creation privilege.", "", "| Measure | Source audit | PostgreSQL |", "|---|---:|---:|"]
    actual_total = 0
    for name, count, missing, minimum, maximum, c_count, negative, negative_without_c, signed in rows:
        source = audit["sheets"][name]
        measures = [("rows", source["rows"], count), ("missing customer IDs", source["missing_customer_ids"], missing),
                    ("C-prefixed rows", source["c_prefix_rows"], c_count),
                    ("negative quantity rows", source["signs"]["quantity"]["negative"], negative),
                    ("negative quantity without C prefix", source["negative_quantity_without_c_prefix_rows"], negative_without_c),
                    ("within-sheet duplicate groups", source["duplicate_groups_within_sheet"], duplicates[name][0]),
                    ("within-sheet excess duplicate rows", source["excess_duplicate_rows_within_sheet"], duplicates[name][1]),
                    ("provisional signed line amount", Decimal(source["provisional_signed_line_total"]), signed)]
        for label, expected_value, actual_value in measures:
            lines.append(f"| {name}: {label} | {expected_value} | {actual_value} |")
            if expected_value != actual_value:
                raise RuntimeError(f"Raw reconciliation mismatch for {name}: {label}: {expected_value} versus {actual_value}")
        for label, expected_value, actual_value in (("earliest timestamp", source["date_min"], str(minimum)),
                                                    ("latest timestamp", source["date_max"], str(maximum))):
            lines.append(f"| {name}: {label} | {expected_value} | {actual_value} |")
            if expected_value != actual_value:
                raise RuntimeError(f"Raw reconciliation mismatch for {name}: {label}")
        actual_total += count
    expected_total = sum(expected.values())
    lines.append(f"| All source rows | {expected_total} | {actual_total} |")
    pair = next(iter(audit["cross_sheet"].values()))
    lines.append(f"| Cross-sheet shared row groups | {pair['exact_duplicate_groups']} | {cross_groups} |")
    lines.append(f"| Cross-sheet matched occurrences | {pair['matched_row_pairs_min_count']} | {cross_matched} |")
    if (actual_total != expected_total or manifest[0] != expected_total or manifest[1] != expected
            or cross_groups != pair["exact_duplicate_groups"] or cross_matched != pair["matched_row_pairs_min_count"]):
        raise RuntimeError("Total, manifest, or cross-sheet reconciliation mismatch")
    lines += ["", "All listed measures reconcile. Raw rows retain duplicate occurrences and source lineage; this report does not define cleaned sales.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Reconciled {actual_total:,} raw rows across {len(rows)} sheets")


if __name__ == "__main__":
    verify()
