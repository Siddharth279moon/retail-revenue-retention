"""Check Phase C extracts against governed PostgreSQL models and observation rules."""

import csv
import json
from decimal import Decimal
from pathlib import Path

from load_raw import connection


TABLES = Path("reports/tables")
REPORTS = Path("reports")
checks = []


def table(name):
    with (TABLES / f"{name}.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def number(value):
    return Decimal(value)


def check(name, condition, detail):
    checks.append({"check": name, "passed": bool(condition), "detail": str(detail)})


def run():
    months = table("monthly_performance")
    cohorts = table("cohort_retention")
    repeats = table("repeat_within_60_days")
    concentration = table("customer_concentration")
    periods = table("concentration_periods")
    matched = table("comparable_years")
    accounts = table("account_review")

    check("25 canonical posting months", len(months) == 25, len(months))
    check("only December 2011 is partial",
          [r["month_start"] for r in months if r["complete_month"] == "false"] == ["2011-12-01"],
          [r["month_start"] for r in months if r["complete_month"] == "false"])
    check("December 2010 is complete", next(r for r in months if r["month_start"] == "2010-12-01")["complete_month"] == "true", "2010-12-01")
    check("partial months have no ordinary growth comparisons",
          all(not r[k] for r in months if r["complete_month"] == "false"
              for k in ("gross_mom_change", "net_mom_change", "gross_yoy_change", "net_yoy_change")),
          "December 2011 growth fields blank")
    check("first-month MoM and first-year YoY absent",
          not months[0]["gross_mom_change"] and all(not r["gross_yoy_change"] for r in months[:12]),
          "unobserved comparison periods blank")

    gross = sum(number(r["gross_sales"]) for r in months)
    credits = sum(number(r["credit_magnitude"]) for r in months)
    net = sum(number(r["net_sales"]) for r in months)
    invoices = sum(int(r["purchase_invoices"]) for r in months)
    check("monthly totals equal Phase B gross, credits, net and invoice count",
          (gross, credits, net, invoices) ==
          (Decimal("19700954.457"), Decimal("719692.94"), Decimal("18981261.517"), 39516),
          f"gross={gross}; credits={credits}; net={net}; invoices={invoices}")
    check("each month reconciles gross, credit and net",
          all(number(r["gross_sales"]) - number(r["credit_magnitude"]) == number(r["net_sales"]) for r in months),
          "25 monthly identities")
    check("identified plus unidentified gross equals all gross",
          all(number(r["identified_gross_sales"]) + number(r["unidentified_gross_sales"]) == number(r["gross_sales"]) for r in months),
          "25 monthly identities")
    check("missing-ID gross equals Phase B",
          sum(number(r["unidentified_gross_sales"]) for r in months) == Decimal("2576013.46"),
          "all posting months")
    check("identified purchase identity",
          all(abs(number(r["active_identified_customers"]) *
                  number(r["invoices_per_active_identified_customer"]) *
                  number(r["average_identified_purchase_invoice_value"]) -
                  number(r["identified_gross_sales"])) < Decimal("0.000001")
              for r in months), "25 monthly products; numeric division precision tolerance £0.000001")
    check("identified invoices do not exceed all purchase invoices",
          all(int(r["identified_purchase_invoices"]) <= int(r["purchase_invoices"]) for r in months),
          "same monthly purchase populations")

    cohort_sizes = {}
    for row in cohorts:
        cohort_sizes.setdefault(row["cohort_month"], set()).add(int(row["cohort_size"]))
    check("one stable denominator per cohort", len(cohort_sizes) == 25 and all(len(s) == 1 for s in cohort_sizes.values()),
          "25 monthly cohorts")
    check("one matrix row per cohort and month index",
          len(cohorts) == len({(r["cohort_month"], r["month_index"]) for r in cohorts}) == 625,
          len(cohorts))
    check("cohort members sum to Phase B identified customers",
          sum(next(iter(s)) for s in cohort_sizes.values()) == 5852, "5,852 identified customers")
    check("activity within original cohort size",
          all(0 <= int(r["active_customers"]) <= int(r["cohort_size"])
              for r in cohorts if r["observation_status"] == "complete"),
          "all fully observable cells")
    check("fully observable cohort cells have numeric activity, including possible zeroes",
          all(r["active_customers"] != "" and r["retention_rate"] != "" and
              (int(r["active_customers"]) != 0 or number(r["retention_rate"]) == 0)
              for r in cohorts if r["observation_status"] == "complete"),
          "no fully observable cell is silently blank; this dataset has no zero-activity complete cells")
    check("future and partial cohort cells are blank",
          all(not r["active_customers"] and not r["retention_rate"]
              for r in cohorts if r["observation_status"] != "complete"),
          "unobserved cells carry no result")
    check("cohort month zero is all members where complete",
          all(int(r["active_customers"]) == int(r["cohort_size"])
              for r in cohorts if r["month_index"] == "0" and r["observation_status"] == "complete"),
          "first observed purchase counts as activity")
    check("earliest cohort marked left-censored",
          all(r["cohort_note"] == "earliest_cohort_left_censored" for r in cohorts if r["cohort_month"] == "2009-12-01"),
          "December 2009")
    check("partial acquisition month marked",
          all(r["cohort_note"] == "partial_acquisition_month" for r in cohorts if r["cohort_month"] == "2011-12-01"),
          "December 2011")

    check("repeat cohorts reconcile to first-observed cohorts",
          all(int(r["first_observed_customers"]) == next(iter(cohort_sizes[r["cohort_month"]])) for r in repeats),
          "25 cohort denominators")
    check("repeat follow-up partitions every cohort",
          all(int(r["eligible_complete_follow_up"]) + int(r["incomplete_follow_up"]) == int(r["first_observed_customers"])
              and int(r["repeat_customers"]) <= int(r["eligible_complete_follow_up"]) for r in repeats),
          "eligible plus ineligible = original cohort")
    check("repeat share uses only complete follow-up",
          all((not r["repeat_share"] if int(r["eligible_complete_follow_up"]) == 0 else
               abs(number(r["repeat_share"]) * int(r["eligible_complete_follow_up"]) -
                   int(r["repeat_customers"])) < Decimal("0.000001")) for r in repeats),
          "eligible cohort denominator")

    check("concentration covers complete months only",
          len(concentration) == 24 and all(r["month_start"] != "2011-12-01" for r in concentration),
          len(concentration))
    month_lookup = {r["month_start"]: r for r in months}
    check("concentration join preserves gross amounts",
          all(number(r["identified_gross_sales"]) == number(month_lookup[r["month_start"]]["identified_gross_sales"])
              and number(r["all_customer_gross_sales"]) == number(month_lookup[r["month_start"]]["gross_sales"])
              for r in concentration), "24 months; no ranking join multiplication")
    period_lookup = {r["period_name"]: r for r in periods}
    check("matched-period concentration reconciles", all(
          number(period_lookup[f"{r['year']}_jan_nov"]["identified_gross_sales"]) == number(r["identified_gross_sales"])
          and number(period_lookup[f"{r['year']}_jan_nov"]["all_customer_gross_sales"]) == number(r["gross_sales"])
          for r in matched), "2010 and 2011 January–November")
    check("account review uses 2011-12-01 cutoff and unique identified accounts",
          len(accounts) == len({r["customer_id"] for r in accounts}) and
          all(r["customer_id"] and r["cutoff_at"] == "2011-12-01 00:00:00" for r in accounts),
          f"{len(accounts)} displayed candidates")
    check("account-review rule holds", all(int(r["historical_purchase_invoices"]) >= 2
          and int(r["preceding_90d_invoices"]) >= 2
          and int(r["recent_90d_invoices"]) * 2 <= int(r["preceding_90d_invoices"])
          for r in accounts), "historical >=2, preceding >=2, recent <= half")
    check("account-review full candidate count is consistent",
          len({r["candidate_count"] for r in accounts}) == 1 and
          int(accounts[0]["candidate_count"]) >= len(accounts),
          f"{len(accounts)} displayed rows; {accounts[0]['candidate_count']} total candidates")

    with connection() as database, database.cursor() as cursor:
        cursor.execute("""SELECT min(invoice_date), max(invoice_date) FROM core.canonical_source""")
        first_at, last_at = cursor.fetchone()
        check("canonical date bounds", str(first_at) == "2009-12-01 07:45:00" and
              str(last_at) == "2011-12-09 12:50:00", f"{first_at} through {last_at}")
        cursor.execute("""SELECT count(*), count(DISTINCT customer_id),
                       count(DISTINCT (customer_id, invoice_key))
                       FROM core.customer_purchase_history""")
        history_rows, unique_customers, unique_pairs = cursor.fetchone()
        check("purchase history has one row per customer and invoice",
              history_rows == unique_pairs and unique_customers == 5852,
              f"{history_rows} history rows; {unique_customers} customers")
        cursor.execute("""SELECT date_trunc('month', first_observed_eligible_purchase)::date,
                       count(*), count(*) FILTER (WHERE first_observed_eligible_purchase + interval '60 days' <=
                           (SELECT max(invoice_date) FROM core.canonical_source))
                       FROM core.customer_purchase_summary GROUP BY 1 ORDER BY 1""")
        actual_followup = {str(month): (total, eligible) for month, total, eligible in cursor.fetchall()}
        check("60-day eligibility independently matches first-purchase timestamps",
              all(actual_followup[r["cohort_month"]] ==
                  (int(r["first_observed_customers"]), int(r["eligible_complete_follow_up"])) for r in repeats),
              "all 25 cohorts; inclusive 60-day end <= final observed timestamp")
        cursor.execute("""SELECT count(*) FROM core.customer_purchase_summary""")
        check("cohort membership unique in governed customer summary", cursor.fetchone()[0] ==
              sum(next(iter(s)) for s in cohort_sizes.values()), "one row per identified customer")

    failed = [item for item in checks if not item["passed"]]
    REPORTS.joinpath("phase_c_checks.json").write_text(json.dumps({"checks": checks, "passed": len(checks) - len(failed),
                                                                     "failed": len(failed)}, indent=2) + "\n", encoding="utf-8")
    lines = ["# Phase C verification", "", f"Passed: {len(checks) - len(failed)}; failed: {len(failed)}.", ""]
    lines += [f"- {'PASS' if item['passed'] else 'FAIL'} — {item['check']}: {item['detail']}" for item in checks]
    REPORTS.joinpath("phase_c_checks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Phase C checks: {len(checks) - len(failed)} passed, {len(failed)} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
