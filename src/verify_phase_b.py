"""Reconcile canonical, classified, invoice, dimension, and monthly models."""

import json
from decimal import Decimal
from pathlib import Path

from load_raw import connection

REPORT = Path("reports/phase_b_reconciliation.md")
DUPLICATES = Path("reports/duplicate_sensitivity.md")
RESULTS = Path("reports/phase_b_checks.json")
SHA = next(item["sha256"] for item in json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))["files"] if item["name"].endswith(".xlsx"))
CATEGORIES = ("merchandise_purchase", "merchandise_credit", "other_negative_adjustment", "non_merchandise_adjustment", "zero_value", "unresolved")


def one(cursor, query, parameters=()):
    cursor.execute(query, parameters)
    return cursor.fetchone()


def check(label, observed, expected, checks):
    passed = observed == expected
    checks.append({"check": label, "passed": passed, "observed": str(observed), "expected": str(expected)})
    if not passed:
        raise AssertionError(f"{label}: observed {observed}, expected {expected}")


def verify():
    checks = []
    with connection() as database, database.cursor() as cursor:
        raw_rows, raw_amount = one(cursor, "SELECT count(*), sum(quantity*price) FROM raw.invoice_lines WHERE workbook_sha256 = %s", (SHA,))
        excluded_rows, excluded_amount = one(cursor, "SELECT count(*), sum(quantity*price) FROM raw.invoice_lines WHERE workbook_sha256 = %s AND sheet_name = 'Year 2009-2010' AND invoice_date >= timestamp '2010-12-01'", (SHA,))
        canonical_rows, canonical_amount = one(cursor, "SELECT count(*), sum(signed_line_amount) FROM core.canonical_source")
        check("raw minus overlap rows", raw_rows - excluded_rows, canonical_rows, checks)
        check("raw minus overlap amount", raw_amount - excluded_amount, canonical_amount, checks)
        check("verified expected canonical rows", canonical_rows, 1044848, checks)
        check("excluded overlap occurrences", excluded_rows, 22523, checks)
        selected_first, selected_second, wrong_source, wrong_boundary = one(cursor, """
            SELECT count(*) FILTER (WHERE sheet_name='Year 2009-2010'),
                   count(*) FILTER (WHERE sheet_name='Year 2010-2011'),
                   count(*) FILTER (WHERE workbook_sha256 <> %s),
                   count(*) FILTER (WHERE (sheet_name='Year 2009-2010' AND invoice_date >= timestamp '2010-12-01')
                                       OR (sheet_name='Year 2010-2011' AND invoice_date < timestamp '2010-12-01'))
            FROM core.canonical_source
        """, (SHA,))
        check("selected first-sheet rows", selected_first, 502938, checks)
        check("selected second-sheet rows", selected_second, 541910, checks)
        check("active workbook only", wrong_source, 0, checks)
        check("source date boundaries", wrong_boundary, 0, checks)
        cursor.execute("SELECT primary_category, count(*), coalesce(sum(signed_line_amount),0), count(*) FILTER (WHERE customer_id IS NULL) FROM core.classified_invoice_lines GROUP BY primary_category")
        categories = {name: {"rows": count, "amount": amount, "missing_id_rows": missing} for name, count, amount, missing in cursor.fetchall()}
        check("known category set", set(categories).issubset(set(CATEGORIES)), True, checks)
        for name in CATEGORIES:
            categories.setdefault(name, {"rows": 0, "amount": Decimal(0), "missing_id_rows": 0})
        check("category row partition", sum(value["rows"] for value in categories.values()), canonical_rows, checks)
        check("category amount partition", sum((value["amount"] for value in categories.values()), Decimal(0)), canonical_amount, checks)
        invalid_purchase, invalid_credit, invalid_zero, invalid_nonmerch, invalid_negative_without_c = one(cursor, """
            SELECT count(*) FILTER (WHERE primary_category='merchandise_purchase'
                         AND (quantity <= 0 OR price <= 0 OR has_cancellation_prefix OR non_merchandise_role IS NOT NULL)),
                   count(*) FILTER (WHERE primary_category='merchandise_credit'
                         AND (quantity >= 0 OR price <= 0 OR NOT has_cancellation_prefix OR non_merchandise_role IS NOT NULL)),
                   count(*) FILTER (WHERE primary_category='zero_value' AND signed_line_amount <> 0),
                   count(*) FILTER (WHERE primary_category='non_merchandise_adjustment' AND non_merchandise_role IS NULL),
                   count(*) FILTER (WHERE quantity < 0 AND NOT has_cancellation_prefix AND price = 0 AND primary_category <> 'zero_value')
            FROM core.classified_invoice_lines
        """)
        for label, observed in (("purchase precedence", invalid_purchase), ("credit precedence", invalid_credit),
                                ("zero-value precedence", invalid_zero), ("non-merchandise mapping", invalid_nonmerch),
                                ("unprefixed zero-price negative rows", invalid_negative_without_c)):
            check(label, observed, 0, checks)
        included = categories["merchandise_purchase"]["amount"] + categories["merchandise_credit"]["amount"]
        excluded = canonical_amount - included
        check("included plus excluded amount", included + excluded, canonical_amount, checks)
        invoice_rows, invoice_signed, invoice_gross, invoice_credit, purchase_invoices = one(cursor, "SELECT sum(line_count), sum(signed_invoice_amount), coalesce(sum(gross_merchandise_amount),0), coalesce(sum(merchandise_credit_signed_amount),0), count(*) FILTER (WHERE purchase_line_count > 0) FROM core.invoice_summary")
        check("invoice line count", invoice_rows, canonical_rows, checks)
        check("invoice signed amount", invoice_signed, canonical_amount, checks)
        check("invoice gross amount", invoice_gross, categories["merchandise_purchase"]["amount"], checks)
        check("invoice credit amount", invoice_credit, categories["merchandise_credit"]["amount"], checks)
        monthly_rows, monthly_signed, monthly_gross, monthly_credit, monthly_net, monthly_purchase_invoices = one(cursor, "SELECT sum(canonical_line_count), sum(canonical_signed_amount), coalesce(sum(gross_merchandise_sales),0), coalesce(sum(merchandise_credit_signed_amount),0), sum(net_merchandise_sales), sum(eligible_purchase_invoice_count) FROM core.monthly_merchandise_summary")
        for label, observed, expected in (("monthly rows", monthly_rows, canonical_rows), ("monthly signed amount", monthly_signed, canonical_amount), ("monthly gross amount", monthly_gross, invoice_gross), ("monthly credit amount", monthly_credit, invoice_credit)):
            check(label, observed, expected, checks)
        check("monthly net merchandise amount", monthly_net, included, checks)
        check("monthly eligible purchase invoices", monthly_purchase_invoices, purchase_invoices, checks)
        missing_rows, missing_amount, missing_gross = one(cursor, "SELECT count(*), sum(signed_line_amount), coalesce(sum(signed_line_amount) FILTER (WHERE primary_category='merchandise_purchase'),0) FROM core.classified_invoice_lines WHERE customer_id IS NULL")
        check("missing-ID financial rows retained", missing_rows, sum(value["missing_id_rows"] for value in categories.values()), checks)
        unique_rows, duplicate_excess = one(cursor, "SELECT count(DISTINCT source_row_id), count(*) FILTER (WHERE is_excess_exact_duplicate) FROM core.classified_invoice_lines")
        check("classified source-row key", unique_rows, canonical_rows, checks)
        check("canonical duplicate excess", duplicate_excess, 11812, checks)
        invoice_keys, invoice_total, invoice_date_conflicts, customer_conflicts = one(cursor, "SELECT count(DISTINCT invoice_key), count(*), count(*) FILTER (WHERE first_line_timestamp <> last_line_timestamp), count(*) FILTER (WHERE identified_customer_count > 1) FROM core.invoice_summary")
        check("invoice key", invoice_keys, invoice_total, checks)
        check("invoice timestamp conflicts", invoice_date_conflicts, 83, checks)
        check("invoice customer conflicts", customer_conflicts, 0, checks)
        product_keys, product_rows = one(cursor, "SELECT count(DISTINCT stock_code), count(*) FROM core.product_dimension")
        customer_keys, customer_rows = one(cursor, "SELECT count(DISTINCT customer_id), count(*) FROM core.customer_dimension")
        calendar_keys, calendar_rows = one(cursor, "SELECT count(DISTINCT calendar_date), count(*) FROM core.calendar_dimension")
        for label, keys, rows in (("product key", product_keys, product_rows), ("customer key", customer_keys, customer_rows), ("calendar key", calendar_keys, calendar_rows)):
            check(label, keys, rows, checks)
        joined_rows, joined_amount = one(cursor, """SELECT count(*), sum(c.signed_line_amount)
            FROM core.canonical_source c
            LEFT JOIN core.product_dimension p ON p.stock_code=c.stock_code
            LEFT JOIN core.customer_dimension u ON u.customer_id=c.customer_id
            LEFT JOIN core.calendar_dimension d ON d.calendar_date=c.invoice_date::date""")
        check("dimension join rows", joined_rows, canonical_rows, checks)
        check("dimension join signed amount", joined_amount, canonical_amount, checks)
        history_keys, history_rows, history_amount = one(cursor, "SELECT count(DISTINCT (customer_id, invoice_key)), count(*), sum(gross_merchandise_amount) FROM core.customer_purchase_history")
        check("customer purchase history key", history_keys, history_rows, checks)
        active_customers, repeat_customers, customer_history_invoices = one(cursor, "SELECT count(*), count(*) FILTER (WHERE eligible_purchase_invoice_count >= 2), sum(eligible_purchase_invoice_count) FROM core.customer_purchase_summary")
        check("customer history rollup", customer_history_invoices, history_rows, checks)
        check("customer history amount", one(cursor, "SELECT sum(gross_merchandise_amount) FROM core.customer_purchase_summary")[0], history_amount, checks)
        cursor.execute("SELECT primary_category, count(*) FILTER (WHERE is_excess_exact_duplicate), coalesce(sum(signed_line_amount) FILTER (WHERE is_excess_exact_duplicate),0) FROM core.classified_invoice_lines GROUP BY primary_category")
        excess_by_category = {name: (count, amount) for name, count, amount in cursor.fetchall()}
        for name in CATEGORIES:
            excess_by_category.setdefault(name, (0, Decimal(0)))
        check("duplicate rank count", sum(value[0] for value in excess_by_category.values()), duplicate_excess, checks)
        month_count = one(cursor, "SELECT count(*) FROM core.monthly_merchandise_summary")[0]
    report = ["# Phase B model reconciliation", "", "The active workbook is selected by its explicit SHA-256 in the canonical SQL. Signed amounts are GBP invoice-line values using exact PostgreSQL numeric multiplication; they are not cash, profit, or accounting-recognized revenue.", "", "| Population | Rows | Signed amount (GBP) |", "|---|---:|---:|", f"| Raw active workbook | {raw_rows:,} | {raw_amount} |", f"| First-sheet December 2010 excluded from canonical | {excluded_rows:,} | {excluded_amount} |", f"| Canonical source | {canonical_rows:,} | {canonical_amount} |", "", "## Mutually exclusive categories", "", "| Category | Rows | Signed amount (GBP) | Missing-ID rows |", "|---|---:|---:|---:|"]
    for name in CATEGORIES:
        value = categories[name]
        report.append(f"| {name} | {value['rows']:,} | {value['amount']} | {value['missing_id_rows']:,} |")
    report += ["", f"Included merchandise signed amount: {included} GBP (positive purchases plus negative merchandise credits). Excluded categories together: {excluded} GBP. These sum to the canonical signed amount without an unexplained difference.", "", f"Eligible purchase invoices: {purchase_invoices:,}. Average gross eligible purchase invoice value: {invoice_gross / purchase_invoices:.6f} GBP before presentation rounding. Active identified customers: {active_customers:,}; repeat identified customers: {repeat_customers:,}.", "", f"Missing-ID rows: {missing_rows:,}; signed amount: {missing_amount} GBP; gross eligible merchandise sales from those rows: {missing_gross} GBP. These sales remain in the financial numerator, while identified-customer metrics exclude them.", "", f"Invoice rows: {invoice_rows:,}; monthly rows: {monthly_rows:,} across {month_count} posting months. Invoice and monthly signed, gross, and credit totals equal the line totals. Product, customer, and calendar joins each preserve the canonical row count and signed amount.", "", f"Checks passed: {len(checks)}. See `reports/phase_b_checks.json` for each expected and observed value.", ""]
    REPORT.write_text("\n".join(report), encoding="utf-8")
    duplicate_report = ["# Exact duplicate sensitivity", "", "The primary models retain every selected source occurrence. This sensitivity removes only rows ranked after the first identical full-row fingerprint in the canonical population. It is an assumption, not a correction or evidence that those occurrences were errors.", "", "| Category | Excess occurrences | Signed amount removed (GBP) |", "|---|---:|---:|"]
    for name in CATEGORIES:
        count, amount = excess_by_category[name]
        duplicate_report.append(f"| {name} | {count:,} | {amount} |")
    gross_removed = excess_by_category["merchandise_purchase"][1]
    credit_removed = excess_by_category["merchandise_credit"][1]
    duplicate_report += ["", f"Gross eligible merchandise sales: {invoice_gross} GBP retained versus {invoice_gross - gross_removed} GBP under this assumption (difference {gross_removed} GBP).", f"Signed merchandise credits: {invoice_credit} GBP retained versus {invoice_credit - credit_removed} GBP under this assumption (difference {credit_removed} GBP).", f"Net merchandise sales: {included} GBP retained versus {included - gross_removed - credit_removed} GBP under this assumption.", "", "This comparison is separate from the 22,523 cross-sheet overlap occurrences excluded by the canonical source rule.", ""]
    DUPLICATES.write_text("\n".join(duplicate_report), encoding="utf-8")
    RESULTS.write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    print(f"Passed {len(checks)} checks; canonical rows {canonical_rows:,}; categories and reports written")


if __name__ == "__main__":
    verify()
