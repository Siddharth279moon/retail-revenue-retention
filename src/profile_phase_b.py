"""Profile canonical source anomalies before choosing transaction categories."""

import json
from pathlib import Path

from load_raw import connection

SHA = next(item["sha256"] for item in json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))["files"] if item["name"].endswith(".xlsx"))
PREDICATE = "workbook_sha256 = %s AND ((sheet_name = 'Year 2009-2010' AND invoice_date < timestamp '2010-12-01') OR (sheet_name = 'Year 2010-2011' AND invoice_date >= timestamp '2010-12-01'))"


def run():
    queries = {
        "boundaries": "SELECT sheet_name, count(*), min(invoice_date), max(invoice_date) FROM raw.invoice_lines WHERE workbook_sha256 = %s GROUP BY sheet_name ORDER BY sheet_name",
        "canonical_count": f"SELECT count(*), sum(quantity*price), count(*) FILTER (WHERE customer_id IS NULL) FROM raw.invoice_lines WHERE {PREDICATE}",
        "canonical_duplicates": f"SELECT count(*) FILTER (WHERE n > 1), coalesce(sum(n-1),0) FROM (SELECT source_fingerprint, count(*) n FROM raw.invoice_lines WHERE {PREDICATE} GROUP BY source_fingerprint) x",
        "c_positive": f"SELECT source_row_id, invoice, stock_code, description, quantity, price FROM raw.invoice_lines WHERE {PREDICATE} AND upper(left(invoice,1)) = 'C' AND quantity > 0 LIMIT 12",
        "negative_no_c": f"SELECT stock_code, description, count(*), sum(quantity*price) FROM raw.invoice_lines WHERE {PREDICATE} AND quantity < 0 AND upper(left(invoice,1)) <> 'C' GROUP BY stock_code, description ORDER BY count(*) DESC LIMIT 30",
        "negative_no_c_positive_price": f"SELECT stock_code, description, count(*), sum(quantity*price) FROM raw.invoice_lines WHERE {PREDICATE} AND quantity < 0 AND upper(left(invoice,1)) <> 'C' AND price > 0 GROUP BY stock_code, description ORDER BY count(*) DESC LIMIT 25",
        "negative_no_c_summary": f"SELECT count(*), count(*) FILTER (WHERE price = 0), count(*) FILTER (WHERE price > 0), count(*) FILTER (WHERE price < 0), sum(quantity*price) FROM raw.invoice_lines WHERE {PREDICATE} AND quantity < 0 AND upper(left(invoice,1)) <> 'C'",
        "zero_negative_price": f"SELECT stock_code, description, sign(price), count(*), sum(quantity*price) FROM raw.invoice_lines WHERE {PREDICATE} AND price <= 0 GROUP BY stock_code, description, sign(price) ORDER BY count(*) DESC LIMIT 30",
        "negative_price_examples": f"SELECT source_row_id, invoice, stock_code, description, quantity, price, quantity*price FROM raw.invoice_lines WHERE {PREDICATE} AND price < 0 ORDER BY source_row_id LIMIT 20",
        "special_codes": f"SELECT stock_code, description, count(*), sum(quantity*price), min(quantity), max(quantity) FROM raw.invoice_lines WHERE {PREDICATE} AND stock_code !~ '^[0-9]{{5}}[A-Za-z]?$' GROUP BY stock_code, description ORDER BY count(*) DESC LIMIT 50",
        "missing_id_examples": f"SELECT source_row_id, invoice, stock_code, description, quantity, price FROM raw.invoice_lines WHERE {PREDICATE} AND customer_id IS NULL ORDER BY source_row_id LIMIT 8",
        "invoice_conflicts": f"SELECT invoice, count(DISTINCT customer_id), count(DISTINCT invoice_date), count(DISTINCT country), count(*) FROM raw.invoice_lines WHERE {PREDICATE} GROUP BY invoice HAVING count(DISTINCT customer_id) > 1 OR count(DISTINCT invoice_date) > 1 ORDER BY count(*) DESC LIMIT 30",
        "invoice_conflict_counts": f"SELECT count(*) FILTER (WHERE customers > 1), count(*) FILTER (WHERE dates > 1), count(*) FILTER (WHERE countries > 1) FROM (SELECT invoice, count(DISTINCT customer_id) customers, count(DISTINCT invoice_date) dates, count(DISTINCT country) countries FROM raw.invoice_lines WHERE {PREDICATE} GROUP BY invoice) x",
        "invoice_date_conflict_examples": f"SELECT invoice, array_agg(DISTINCT invoice_date ORDER BY invoice_date), count(DISTINCT customer_id), count(*) FROM raw.invoice_lines WHERE {PREDICATE} GROUP BY invoice HAVING count(DISTINCT invoice_date)>1 ORDER BY count(*) DESC LIMIT 12",
        "invoice_instance_conflicts": f"SELECT count(*) FILTER (WHERE customers > 1), count(*) FILTER (WHERE countries > 1) FROM (SELECT invoice, invoice_date, count(DISTINCT customer_id) customers, count(DISTINCT country) countries FROM raw.invoice_lines WHERE {PREDICATE} GROUP BY invoice, invoice_date) x",
        "invoice_date_spread": f"SELECT max(last_date-first_date), count(*) FILTER (WHERE last_date::date <> first_date::date) FROM (SELECT invoice, min(invoice_date) first_date, max(invoice_date) last_date FROM raw.invoice_lines WHERE {PREDICATE} GROUP BY invoice) x",
        "code_totals": f"SELECT stock_code, count(*), sum(quantity*price) FROM raw.invoice_lines WHERE {PREDICATE} AND (stock_code !~ '^[0-9]{{5}}[A-Za-z]?$' OR upper(stock_code) IN ('POST','D','M','DOT','C2','BANK CHARGES','AMAZONFEE','S','B','PADS','CRUK')) GROUP BY stock_code ORDER BY count(*) DESC LIMIT 60",
        "canonical_duplicate_examples": "SELECT invoice, stock_code, description, quantity, price, count(*) FROM core.canonical_source GROUP BY source_fingerprint, invoice, stock_code, description, quantity, price HAVING count(*) > 1 ORDER BY count(*) DESC LIMIT 12",
        "unresolved_groups": "SELECT stock_code, description, count(*), sum(signed_line_amount) FROM core.classified_invoice_lines WHERE primary_category = 'unresolved' GROUP BY stock_code, description ORDER BY count(*) DESC LIMIT 25",
        "non_merchandise_groups": "SELECT stock_code, non_merchandise_role, count(*), sum(signed_line_amount) FROM core.classified_invoice_lines WHERE primary_category = 'non_merchandise_adjustment' GROUP BY stock_code, non_merchandise_role ORDER BY count(*) DESC",
        "dimension_variants": "SELECT (SELECT count(*) FROM core.product_dimension WHERE description_variant_count > 1), (SELECT count(*) FROM core.customer_dimension WHERE country_variant_count > 1)",
    }
    result = {}
    with connection() as db, db.cursor() as cur:
        for name, query in queries.items():
            cur.execute(query, (SHA,) if "%s" in query else ())
            result[name] = [[str(v) if v is not None else None for v in row] for row in cur.fetchall()]
            print(name, len(result[name]))
    Path("reports/phase_b_profile.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
