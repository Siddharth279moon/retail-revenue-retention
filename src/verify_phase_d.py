"""Audit historical snapshots and test point-in-time boundaries."""

import json
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from build_phase_d import CONFIG, EXPORT, MANIFEST, digest, scoring_dates, validate_coverage
from load_raw import connection


REPORTS = Path("reports")
checks = []


def check(name, passed, detail=""):
    checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})


def zero_count(cursor, name, sql):
    cursor.execute(sql)
    failures = cursor.fetchone()[0]
    check(name, failures == 0, f"violating rows: {failures}")


def fixture_measure(cursor, table, at):
    cursor.execute(f"""SELECT count(*) FILTER (WHERE purchased_at >= %s - interval '90 days'
                                             AND purchased_at < %s),
                               coalesce(sum(amount) FILTER (WHERE purchased_at >= %s - interval '90 days'
                                                             AND purchased_at < %s), 0),
                               count(*) FILTER (WHERE purchased_at >= %s
                                                 AND purchased_at < %s + interval '60 days')
                        FROM {table}""", (at, at, at, at, at, at))
    return cursor.fetchone()


def fixture_line_features(cursor, at):
    cursor.execute("""SELECT count(DISTINCT stock_code) FILTER
                            (WHERE line_type = 'purchase' AND posted_at >= %s - interval '90 days'
                               AND posted_at < %s),
                           coalesce(sum(amount) FILTER
                            (WHERE line_type = 'credit' AND posted_at >= %s - interval '90 days'
                               AND posted_at < %s), 0)
                      FROM fixture_mutation_lines""", (at, at, at, at))
    return cursor.fetchone()


def run_fixtures(cursor):
    at = datetime(2011, 5, 1)
    cursor.execute("CREATE TEMP TABLE fixture_purchases (invoice_key text, purchased_at timestamp, amount numeric)")
    cursor.executemany("INSERT INTO fixture_purchases VALUES (%s, %s, %s)", [
        ("lookback_start", at - timedelta(days=90), Decimal("1")),
        ("before_t", at - timedelta(microseconds=1), Decimal("2")),
        ("at_t", at, Decimal("3")),
        ("before_end", at + timedelta(days=60) - timedelta(microseconds=1), Decimal("4")),
        ("at_end", at + timedelta(days=60), Decimal("5")),
    ])
    result = fixture_measure(cursor, "fixture_purchases", at)
    check("half-open purchase boundary fixtures", result == (2, Decimal("3"), 2),
          f"90-day feature invoices, feature amount, 60-day outcome invoices: {result}")

    cursor.execute("CREATE TEMP TABLE fixture_mutations (invoice_key text, purchased_at timestamp, amount numeric)")
    cursor.execute("INSERT INTO fixture_mutations VALUES ('historical', %s, 7)",
                   (at - timedelta(days=10),))
    before = fixture_measure(cursor, "fixture_mutations", at)
    cursor.execute("INSERT INTO fixture_mutations VALUES ('future_inside', %s, 11)",
                   (at + timedelta(days=10),))
    inside = fixture_measure(cursor, "fixture_mutations", at)
    cursor.execute("INSERT INTO fixture_mutations VALUES ('future_end', %s, 13)",
                   (at + timedelta(days=60),))
    after = fixture_measure(cursor, "fixture_mutations", at)
    check("isolated future mutation leaves historical features unchanged",
          before[:2] == inside[:2] == after[:2], f"before={before}; after={after}")
    check("isolated future mutation changes only an in-window outcome",
          before[2] == 0 and inside[2] == after[2] == 1,
          f"before={before[2]}; inside={inside[2]}; exclusive end={after[2]}")

    cursor.execute("CREATE TEMP TABLE fixture_mutation_lines (line_type text, stock_code text, posted_at timestamp, amount numeric)")
    cursor.executemany("INSERT INTO fixture_mutation_lines VALUES (%s, %s, %s, %s)", [
        ("purchase", "A", at - timedelta(days=10), Decimal("7")),
        ("credit", "A", at - timedelta(days=20), Decimal("2")),
    ])
    line_before = fixture_line_features(cursor, at)
    cursor.executemany("INSERT INTO fixture_mutation_lines VALUES (%s, %s, %s, %s)", [
        ("purchase", "B", at + timedelta(days=10), Decimal("11")),
        ("credit", "B", at + timedelta(days=10), Decimal("3")),
    ])
    line_after = fixture_line_features(cursor, at)
    check("future product and credit lines leave pre-score features unchanged",
          line_before == line_after == (1, Decimal("2")),
          f"before={line_before}; after={line_after}")


def truncation_samples(cursor):
    cursor.execute("""SELECT DISTINCT ON (s.scoring_at) s.customer_id, s.scoring_at,
                          s.days_since_last_purchase, s.purchase_invoices_90d,
                          s.gross_purchase_sales_90d, s.days_since_first_observed_purchase,
                          s.typical_purchase_gap_days, s.purchase_gap_observations,
                          s.distinct_products_90d, s.posted_merchandise_credits_90d
                      FROM prediction.snapshot_features AS s
                      ORDER BY s.scoring_at, s.customer_id""")
    samples = cursor.fetchall()
    mismatches = []
    for customer, at, recency, invoices_90d, gross_90d, tenure, gap_mean, gap_count, products, credits in samples:
        cursor.execute("""WITH truncated AS (
                            SELECT first_line_timestamp, gross_merchandise_amount,
                                   lag(first_line_timestamp) OVER
                                     (ORDER BY first_line_timestamp, invoice_key) AS prior_at
                            FROM prediction.purchase_invoices
                            WHERE customer_id = %s AND first_line_timestamp < %s
                          )
                          SELECT extract(epoch FROM (%s - max(first_line_timestamp))) / 86400,
                                 count(*) FILTER (WHERE first_line_timestamp >= %s - interval '90 days'),
                                 coalesce(sum(gross_merchandise_amount) FILTER
                                   (WHERE first_line_timestamp >= %s - interval '90 days'), 0),
                                 extract(epoch FROM (%s - min(first_line_timestamp))) / 86400,
                                 avg(extract(epoch FROM (first_line_timestamp - prior_at)) / 86400),
                                 count(prior_at)
                          FROM truncated""", (customer, at, at, at, at, at))
        actual = cursor.fetchone()
        cursor.execute("""SELECT count(DISTINCT stock_code) FROM prediction.purchase_product_lines
                          WHERE customer_id = %s AND posted_at >= %s - interval '90 days'
                            AND posted_at < %s""", (customer, at, at))
        actual += (cursor.fetchone()[0],)
        cursor.execute("""SELECT coalesce(sum(credit_magnitude), 0)
                          FROM prediction.posted_credit_lines
                          WHERE customer_id = %s AND posted_at >= %s - interval '90 days'
                            AND posted_at < %s""", (customer, at, at))
        actual += (cursor.fetchone()[0],)
        expected = (recency, invoices_90d, gross_90d, tenure, gap_mean, gap_count, products, credits)
        if actual != expected:
            mismatches.append((customer, str(at)))
    check("truncation reproduces selected historical features", not mismatches,
          f"{len(samples)} scoring months checked; mismatches: {mismatches[:3]}")


def run():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    dates = scoring_dates(config)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    check("configured schedule has 12 train, 2 validation, 3 test months",
          [sum(split == name for _, split in dates) for name in ("train", "validation", "test")] == [12, 2, 3],
          "coverage adjustment removed only March 2010")
    check("frozen split dates retain the coverage-based schedule",
          [at.strftime("%Y-%m-%d") for at, split in dates if split == "train"] ==
              [f"{year:04d}-{month:02d}-01" for year, month in
               [(2010, month) for month in range(4, 13)] + [(2011, month) for month in range(1, 4)]]
          and [at.strftime("%Y-%m-%d") for at, split in dates if split == "validation"] ==
              ["2011-05-01", "2011-06-01"]
          and [at.strftime("%Y-%m-%d") for at, split in dates if split == "test"] ==
              ["2011-08-01", "2011-09-01", "2011-10-01"],
          "train April 2010–March 2011; validation May/June 2011; test August–October 2011")
    check("local export matches recorded fingerprint", digest(EXPORT) == manifest["export_sha256"],
          manifest["export_sha256"])
    check("manifest input fingerprints match files",
          all(digest(Path(path)) == value for path, value in manifest["input_file_sha256"].items()),
          "source policy, config, dictionary, and SQL")

    with connection() as database, database.cursor() as cursor:
        cursor.execute("SELECT min(invoice_date), max(invoice_date) FROM core.canonical_source")
        source_first, source_last = cursor.fetchone()
        validate_coverage(dates, source_first, source_last)
        check("every selected scoring window is observed",
              dates[0][0] - timedelta(days=90) >= source_first and
              dates[-1][0] + timedelta(days=60) <= source_last,
              f"source {source_first} through {source_last}")
        by_split = {name: [at for at, split in dates if split == name]
                    for name in ("train", "validation", "test")}
        check("train and validation labels mature before next split",
              max(by_split["train"]) + timedelta(days=60) <= min(by_split["validation"])
              and max(by_split["validation"]) + timedelta(days=60) <= min(by_split["test"]),
              "last train end 2011-04-30; first validation 2011-05-01; last validation end 2011-07-31; first test 2011-08-01")
        cursor.execute("SELECT scoring_at, split_name FROM prediction.scoring_dates ORDER BY scoring_at")
        check("database scoring dates equal frozen configuration", cursor.fetchall() == dates,
              "17 first-of-month timestamps")
        zero_count(cursor, "unique snapshot feature keys", """SELECT count(*) - count(DISTINCT (customer_id, scoring_at))
                    FROM prediction.snapshot_features""")
        zero_count(cursor, "unique observed outcome keys", """SELECT count(*) - count(DISTINCT (customer_id, scoring_at))
                    FROM prediction.observed_outcomes""")
        zero_count(cursor, "unique split membership keys", """SELECT count(*) - count(DISTINCT (customer_id, scoring_at))
                    FROM prediction.split_membership""")
        zero_count(cursor, "all three model layers have the same keys", """SELECT
                    (SELECT count(*) FROM prediction.snapshot_features AS f
                     FULL JOIN prediction.observed_outcomes AS o USING (customer_id, scoring_at)
                     WHERE f.customer_id IS NULL OR o.customer_id IS NULL)
                    + (SELECT count(*) FROM prediction.snapshot_features AS f
                       FULL JOIN prediction.split_membership AS m USING (customer_id, scoring_at)
                       WHERE f.customer_id IS NULL OR m.customer_id IS NULL)""")
        zero_count(cursor, "each snapshot is exactly 90-day purchase eligible", """SELECT count(*)
                    FROM prediction.snapshot_features AS f
                    WHERE NOT EXISTS (SELECT 1 FROM prediction.purchase_invoices AS h
                         WHERE h.customer_id = f.customer_id
                           AND h.first_line_timestamp >= f.scoring_at - interval '90 days'
                           AND h.first_line_timestamp < f.scoring_at)""")
        zero_count(cursor, "no eligible customer snapshot is omitted", """SELECT count(*) FROM (
                    SELECT DISTINCT h.customer_id, d.scoring_at
                    FROM prediction.scoring_dates AS d JOIN prediction.purchase_invoices AS h
                      ON h.first_line_timestamp >= d.scoring_at - interval '90 days'
                     AND h.first_line_timestamp < d.scoring_at
                    EXCEPT SELECT customer_id, scoring_at FROM prediction.snapshot_features) AS missing""")
        zero_count(cursor, "feature source timestamps precede scoring", """SELECT count(*)
                    FROM prediction.snapshot_features
                    WHERE last_purchase_at >= scoring_at OR first_observed_purchase_at >= scoring_at
                       OR max_invoice_line_at >= scoring_at OR max_product_line_at >= scoring_at
                       OR max_credit_line_at >= scoring_at""")
        zero_count(cursor, "outcomes lie in half-open 60-day window", """SELECT count(*)
                    FROM prediction.observed_outcomes
                    WHERE outcome_end_exclusive <> scoring_at + interval '60 days'
                       OR first_outcome_purchase_at < scoring_at
                       OR first_outcome_purchase_at >= outcome_end_exclusive
                       OR (repeat_purchase_60d = 1) <> (outcome_purchase_invoices > 0)""")
        zero_count(cursor, "every outcome has complete follow-up", """SELECT count(*)
                    FROM prediction.observed_outcomes
                    WHERE outcome_end_exclusive > (SELECT max(invoice_date) FROM core.canonical_source)""")
        zero_count(cursor, "purchase counts and amounts reconcile without joins", """SELECT count(*)
                    FROM prediction.snapshot_features AS f
                    JOIN LATERAL (
                      SELECT count(*) FILTER (WHERE first_line_timestamp >= f.scoring_at - interval '30 days') AS n30,
                             count(*) FILTER (WHERE first_line_timestamp >= f.scoring_at - interval '60 days') AS n60,
                             count(*) FILTER (WHERE first_line_timestamp >= f.scoring_at - interval '90 days') AS n90,
                             coalesce(sum(gross_merchandise_amount) FILTER
                               (WHERE first_line_timestamp >= f.scoring_at - interval '30 days'), 0) AS g30,
                             coalesce(sum(gross_merchandise_amount) FILTER
                               (WHERE first_line_timestamp >= f.scoring_at - interval '60 days'), 0) AS g60,
                             coalesce(sum(gross_merchandise_amount) FILTER
                               (WHERE first_line_timestamp >= f.scoring_at - interval '90 days'), 0) AS g90
                      FROM prediction.purchase_invoices AS h
                      WHERE h.customer_id = f.customer_id AND h.first_line_timestamp < f.scoring_at
                    ) AS a ON true
                    WHERE (f.purchase_invoices_30d, f.purchase_invoices_60d, f.purchase_invoices_90d,
                           f.gross_purchase_sales_30d, f.gross_purchase_sales_60d,
                           f.gross_purchase_sales_90d) IS DISTINCT FROM
                          (a.n30, a.n60, a.n90, a.g30, a.g60, a.g90)""")
        zero_count(cursor, "outcome invoice counts reconcile independently", """SELECT count(*)
                    FROM prediction.observed_outcomes AS o
                    JOIN LATERAL (
                       SELECT count(*) AS n, min(first_line_timestamp) AS first_at
                       FROM prediction.purchase_invoices AS h
                       WHERE h.customer_id = o.customer_id
                         AND h.first_line_timestamp >= o.scoring_at
                         AND h.first_line_timestamp < o.outcome_end_exclusive
                    ) AS a ON true
                    WHERE (o.outcome_purchase_invoices, o.first_outcome_purchase_at)
                          IS DISTINCT FROM (a.n, a.first_at)""")
        zero_count(cursor, "feature window ordering and nonzero eligibility", """SELECT count(*)
                    FROM prediction.snapshot_features
                    WHERE purchase_invoices_90d < 1 OR purchase_invoices_30d > purchase_invoices_60d
                       OR purchase_invoices_60d > purchase_invoices_90d
                       OR gross_purchase_sales_30d > gross_purchase_sales_60d
                       OR gross_purchase_sales_60d > gross_purchase_sales_90d
                       OR average_purchase_invoice_value_90d <> gross_purchase_sales_90d / purchase_invoices_90d
                       OR (typical_purchase_gap_days IS NULL) <> (purchase_gap_observations = 0)""")
        zero_count(cursor, "invoice source is unique and matches Phase B", """SELECT
                    (SELECT count(*) - count(DISTINCT (customer_id, invoice_key))
                     FROM prediction.purchase_invoices)
                    + abs((SELECT count(*) FROM prediction.purchase_invoices)
                        - (SELECT count(*) FROM core.customer_purchase_history))""")
        truncation_samples(cursor)
        run_fixtures(cursor)

        cursor.execute("""SELECT d.split_name, d.scoring_at,
                          count(f.customer_id) AS snapshot_rows,
                          count(DISTINCT f.customer_id) AS distinct_customers,
                          (SELECT count(DISTINCT h.customer_id) FROM prediction.purchase_invoices AS h
                           WHERE h.first_line_timestamp >= d.scoring_at - interval '90 days'
                             AND h.first_line_timestamp < d.scoring_at) AS eligible_population,
                          count(*) FILTER (WHERE f.typical_purchase_gap_days IS NULL) AS gap_unavailable,
                          count(*) FILTER (WHERE f.distinct_products_90d = 0) AS zero_products,
                          count(*) FILTER (WHERE f.days_since_last_purchase IS NULL
                                            OR f.average_purchase_invoice_value_90d IS NULL
                                            OR f.distinct_products_90d IS NULL
                                            OR f.days_since_first_observed_purchase IS NULL
                                            OR f.posted_merchandise_credits_90d IS NULL) AS other_missing,
                          coalesce(sum(o.repeat_purchase_60d), 0) AS repeats
                          FROM prediction.scoring_dates AS d
                          LEFT JOIN prediction.snapshot_features AS f USING (scoring_at)
                          LEFT JOIN prediction.observed_outcomes AS o USING (customer_id, scoring_at)
                          GROUP BY d.split_name, d.scoring_at ORDER BY d.scoring_at""")
        month_rows = cursor.fetchall()
        cursor.execute("""SELECT m.split_name, count(*), count(DISTINCT m.customer_id),
                          sum(o.repeat_purchase_60d),
                          count(*) FILTER (WHERE f.typical_purchase_gap_days IS NULL),
                          count(*) FILTER (WHERE f.distinct_products_90d = 0)
                          FROM prediction.split_membership AS m
                          JOIN prediction.observed_outcomes AS o USING (customer_id, scoring_at)
                          JOIN prediction.snapshot_features AS f USING (customer_id, scoring_at)
                          GROUP BY m.split_name
                          ORDER BY CASE m.split_name WHEN 'train' THEN 1
                            WHEN 'validation' THEN 2 ELSE 3 END""")
        split_rows = cursor.fetchall()
        cursor.execute("""SELECT a.split_name, b.split_name, count(*) FROM
                          (SELECT DISTINCT split_name, customer_id FROM prediction.split_membership) AS a
                          JOIN (SELECT DISTINCT split_name, customer_id FROM prediction.split_membership) AS b
                            ON a.customer_id = b.customer_id AND a.split_name < b.split_name
                          GROUP BY a.split_name, b.split_name ORDER BY a.split_name, b.split_name""")
        overlaps = cursor.fetchall()

    check("monthly eligible population equals snapshot rows",
          all(row[2] == row[4] == row[3] for row in month_rows), "17 scoring months")
    check("manifest export count equals database snapshot count",
          manifest["export_rows"] == sum(row[2] for row in month_rows), manifest["export_rows"])
    failed = [item for item in checks if not item["passed"]]
    audit = {
        "source_coverage": {"first": str(source_first), "last": str(source_last)},
        "monthly": [{"split": split, "scoring_at": str(at), "lookback_start_inclusive": str(at - timedelta(days=90)),
                     "outcome_end_exclusive": str(at + timedelta(days=60)), "snapshot_rows": n,
                     "distinct_customers": customers, "eligible_population": eligible,
                     "gap_unavailable": gaps, "zero_products": products, "other_missing": missing,
                     "repeat_count": repeats, "repeat_rate": str(Decimal(repeats) / n) if n else None}
                    for split, at, n, customers, eligible, gaps, products, missing, repeats in month_rows],
        "splits": [{"split": name, "snapshot_rows": n, "distinct_customers": customers,
                    "repeat_count": repeats, "repeat_rate": str(Decimal(repeats) / n),
                    "gap_unavailable": gaps, "zero_products": products}
                   for name, n, customers, repeats, gaps, products in split_rows],
        "customer_overlap": [{"first_split": a, "second_split": b, "customers": count}
                             for a, b, count in overlaps],
    }
    REPORTS.joinpath("phase_d_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    REPORTS.joinpath("phase_d_checks.json").write_text(json.dumps({"passed": len(checks) - len(failed),
        "failed": len(failed), "checks": checks}, indent=2) + "\n", encoding="utf-8")
    lines = ["# Phase D dataset audit", "",
             "First-of-month scoring; eligible purchase in [t − 90 days, t); outcome purchase in [t, t + 60 days).",
             "The March 2010 proposal was excluded because its lookback starts before the first observed source timestamp.", "",
             "| Split | Scoring date | Lookback start | Outcome end (exclusive) | Rows / eligible customers | Gap unavailable | Zero products | Other missing | Repeat count | Repeat rate |",
             "|---|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in audit["monthly"]:
        lines.append(f"| {row['split']} | {row['scoring_at'][:10]} | {row['lookback_start_inclusive'][:10]} | "
                     f"{row['outcome_end_exclusive'][:10]} | {row['snapshot_rows']:,} | "
                     f"{row['gap_unavailable']:,} | {row['zero_products']:,} | {row['other_missing']:,} | "
                     f"{row['repeat_count']:,} | {Decimal(row['repeat_rate'])*100:.2f}% |")
    lines += ["", "## Split totals", "",
              "| Split | Snapshot rows | Distinct customers | Gap unavailable | Zero products | Repeat count | Repeat rate |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for row in audit["splits"]:
        lines.append(f"| {row['split']} | {row['snapshot_rows']:,} | {row['distinct_customers']:,} | "
                     f"{row['gap_unavailable']:,} | {row['zero_products']:,} | "
                     f"{row['repeat_count']:,} | {Decimal(row['repeat_rate'])*100:.2f}% |")
    lines += ["", "## Customers appearing in both splits", ""]
    lines += [f"- {row['first_split']} and {row['second_split']}: {row['customers']:,} customers"
              for row in audit["customer_overlap"]]
    lines += ["", "The same customer can have several monthly snapshots. Adjacent 60-day outcome windows within a split may overlap, so rows are dependent. The historical test is reserved for later model comparison, but Phase C already examined aggregate patterns across these dates. It is not a completely unseen dataset or prospective validation.",
              "", "## Verification", "", f"Passed: {len(checks)-len(failed)}; failed: {len(failed)}.", ""]
    lines += [f"- {'PASS' if item['passed'] else 'FAIL'} — {item['name']}: {item['detail']}" for item in checks]
    REPORTS.joinpath("phase_d_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Phase D checks: {len(checks)-len(failed)} passed, {len(failed)} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
