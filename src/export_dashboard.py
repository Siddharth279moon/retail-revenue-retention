"""Export governed Phase C facts and frozen Phase E2 scores for local Power BI Import."""

import argparse
import csv
import hashlib
import json
import math
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from load_raw import connection
from phase_e1_metrics import review_budget
from run_phase_c import serialize


ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql" / "analysis"
E2_MANIFEST = ROOT / "reports" / "phase_e2_manifest.json"
E2_RESULTS = ROOT / "reports" / "phase_e2_results.json"
PREDICTIONS = ROOT / "data" / "processed" / "phase_e2" / "test_predictions.csv"
SNAPSHOTS = ROOT / "data" / "processed" / "phase_d_model_export.csv"
REPORT = ROOT / "reports" / "phase_f_reconciliation.json"
SQL_FILES = ("monthly_performance", "customer_concentration", "cohort_retention",
             "repeat_within_60_days")
MONTHLY_COLUMNS = ("month_start", "complete_month", "gross_sales", "credit_magnitude",
                   "net_sales", "purchase_invoices", "average_purchase_invoice_value")
CONCENTRATION_COLUMNS = ("month_start", "identified_customer_count", "identified_gross_sales",
                         "top_10_sales", "top_1_percent_sales", "top_10_percent_sales",
                         "top_10_share", "top_1_percent_share", "top_10_percent_share")
REVIEW_COLUMNS = ("scoring_month", "customer_id", "review_rank", "inactivity_probability",
                  "days_since_last_purchase", "purchase_invoices_30d", "purchase_invoices_90d",
                  "gross_purchase_sales_90d", "posted_merchandise_credits_90d",
                  "in_top_10pct", "in_top_20pct")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".dashboard_", suffix=".csv", dir=path.parent)
    try:
        with os.fdopen(handle, "w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def guarded_output_dir(raw):
    result = (ROOT / raw).resolve()
    require(result.is_relative_to(ROOT / "data" / "processed" / "dashboard"),
            "Dashboard export folder must stay under this project's ignored data/processed/dashboard/")
    return result


def verify_frozen_inputs():
    manifest = json.loads(E2_MANIFEST.read_text(encoding="utf-8"))
    require(manifest["kind"] == "initial_historical_test_evaluation", "Expected preserved initial E2 run")
    for name in ("reports/phase_e2_monthly.csv", "reports/phase_e2_aggregate.csv",
                 "reports/phase_e2_comparison.csv", "reports/phase_e2_results.json",
                 "data/processed/phase_e2/test_predictions.csv"):
        require(sha256(ROOT / name) == manifest["outputs_sha256"][name], f"Changed E2 result: {name}")
    require(sha256(SNAPSHOTS) == manifest["phase_d_export_sha256"], "Changed Phase D export")
    require(sha256(ROOT / manifest["evaluation_config_path"]) == manifest["evaluation_config_sha256"],
            "Changed E2 evaluation contract")
    return manifest


def postgres_sources():
    phase_c = json.loads((ROOT / "reports/tables/query_manifest.json").read_text(encoding="utf-8"))
    source_manifest = json.loads((ROOT / "docs/source_manifest.json").read_text(encoding="utf-8"))
    workbook_hashes = [item["sha256"] for item in source_manifest["files"] if item["name"].endswith(".xlsx")]
    require(len(workbook_hashes) == 1 and phase_c["active_workbook_sha256"] == workbook_hashes[0],
            "Phase C source workbook differs from active manifest")
    prior = {Path(item["query"]).stem: item for item in phase_c["outputs"]}
    results = {}
    with connection() as database, database.cursor() as cursor:
        for name in SQL_FILES:
            sql_path = SQL_DIR / f"{name}.sql"
            require(sha256(sql_path) == prior[name]["query_sha256"], f"Changed governed SQL: {name}")
            cursor.execute(sql_path.read_text(encoding="utf-8"))
            headers = [column.name for column in cursor.description]
            rows = [dict(zip(headers, [serialize(value) for value in record], strict=True))
                    for record in cursor.fetchall()]
            require(headers == prior[name]["columns"] and rows == read_csv(ROOT / prior[name]["csv"]),
                    f"PostgreSQL result differs from Phase C output: {name}")
            results[name] = rows
    return results, {name: prior[name]["query_sha256"] for name in SQL_FILES}


def read_review_accounts(manifest):
    config = json.loads((ROOT / manifest["evaluation_config_path"]).read_text(encoding="utf-8"))
    months = config["test_months"]
    selected = config["selected_candidate"]
    predictions = {}
    for row in read_csv(PREDICTIONS):
        if row["method"] != selected:
            continue
        key = row["scoring_at"], row["customer_id"]
        require(key not in predictions, f"Duplicate selected prediction: {key}")
        require(row["scoring_at"] in months, "Unexpected scoring date in selected prediction")
        require(math.isclose(float(row["inactivity_probability"]),
                             1 - float(row["repeat_purchase_probability"]), abs_tol=1e-12),
                "Class probability mapping changed")
        predictions[key] = row
    require(len(predictions) == config["expected_test_rows"], "Selected prediction count changed")
    snapshots = {}
    with SNAPSHOTS.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["split_name"] != "test":
                continue
            key = row["scoring_at"][:10], row["customer_id"]
            require(key not in snapshots, f"Duplicate snapshot key: {key}")
            snapshots[key] = row
    require(set(snapshots) == set(predictions), "Snapshot and prediction keys differ")
    by_month = defaultdict(list)
    for key, prediction in predictions.items():
        month, customer_id = key
        snapshot = snapshots[key]
        by_month[month].append({
            "scoring_month": month, "customer_id": customer_id,
            "inactivity_probability": prediction["inactivity_probability"],
            "days_since_last_purchase": snapshot["days_since_last_purchase"],
            "purchase_invoices_30d": snapshot["purchase_invoices_30d"],
            "purchase_invoices_90d": snapshot["purchase_invoices_90d"],
            "gross_purchase_sales_90d": snapshot["gross_purchase_sales_90d"],
            "posted_merchandise_credits_90d": snapshot["posted_merchandise_credits_90d"],
        })
    comparison = {row["month"]: row for row in read_csv(ROOT / "reports/phase_e2_comparison.csv")}
    selected_monthly = {row["month"]: row for row in read_csv(ROOT / "reports/phase_e2_monthly.csv")
                        if row["method"] == selected}
    results = []
    for month in months:
        rows = by_month[month]
        rows.sort(key=lambda row: (-float(row["inactivity_probability"]), row["customer_id"]))
        budget_10 = review_budget(len(rows), fraction=.1)
        budget_20 = review_budget(len(rows), fraction=.2)
        require(len(rows) == int(comparison[month]["eligible_accounts"])
                and budget_10 == int(comparison[month]["review_budget"]), "Review population/budget changed")
        inactive_10 = sum(snapshots[(month, row["customer_id"])]["repeat_purchase_60d"] == "0"
                          for row in rows[:budget_10])
        inactive_20 = sum(snapshots[(month, row["customer_id"])]["repeat_purchase_60d"] == "0"
                          for row in rows[:budget_20])
        require(inactive_10 == int(comparison[month]["selected_true_inactivity_captured"])
                and inactive_20 == int(selected_monthly[month]["top_20pct_found_inactive"]),
                "Frozen ranking no longer reproduces E2 review capture")
        for rank, row in enumerate(rows, 1):
            row["review_rank"] = rank
            row["in_top_10pct"] = "true" if rank <= budget_10 else "false"
            row["in_top_20pct"] = "true" if rank <= budget_20 else "false"
            results.append(row)
    return results, by_month


def export(output_dir):
    export_time = datetime.now(timezone.utc).isoformat()
    manifest = verify_frozen_inputs()
    sources, sql_hashes = postgres_sources()
    monthly = sources["monthly_performance"]
    concentration = sources["customer_concentration"]
    retention = sources["cohort_retention"]
    repeat = sources["repeat_within_60_days"]
    account_rows, by_month = read_review_accounts(manifest)

    tables = {}
    def add(name, fields, rows):
        require(all(set(fields) == set(row) for row in rows), f"Unexpected columns in {name}")
        path = output_dir / f"{name}.csv"
        write_csv(path, fields, rows)
        tables[name] = {"file": path.name, "rows": len(rows), "sha256": sha256(path), "columns": list(fields)}

    add("dim_month", ("month_start", "complete_month"),
        [{key: row[key] for key in ("month_start", "complete_month")} for row in monthly])
    add("monthly_sales", MONTHLY_COLUMNS,
        [{key: row[key] for key in MONTHLY_COLUMNS} for row in monthly])
    add("sales_coverage", ("month_start", "id_status", "gross_sales"),
        [{"month_start": row["month_start"], "id_status": status, "gross_sales": row[field]}
         for row in monthly for status, field in (("Identified", "identified_gross_sales"),
                                                   ("Unidentified", "unidentified_gross_sales"))])
    add("customer_concentration", CONCENTRATION_COLUMNS,
        [{key: row[key] for key in CONCENTRATION_COLUMNS} for row in concentration])
    cohort_sizes = {}
    for row in retention:
        month = row["cohort_month"]
        values = {key: row[key] for key in ("cohort_month", "cohort_size", "cohort_note")}
        require(month not in cohort_sizes or cohort_sizes[month] == values, "Inconsistent cohort denominator")
        cohort_sizes[month] = values
    add("cohort_sizes", ("cohort_month", "cohort_size", "cohort_note"),
        [cohort_sizes[month] for month in sorted(cohort_sizes)])
    retention_fields = ("cohort_month", "month_index", "activity_month", "observation_status",
                        "active_customers", "retention_rate")
    add("cohort_retention", retention_fields,
        [{key: row[key] for key in retention_fields} for row in retention])
    repeat_fields = tuple(repeat[0])
    add("cohort_repeat_60d", repeat_fields, repeat)
    add("review_accounts", REVIEW_COLUMNS, account_rows)
    add("review_capacity", ("capacity_label", "capacity_fraction"),
        [{"capacity_label": "10%", "capacity_fraction": "0.1"},
         {"capacity_label": "20%", "capacity_fraction": "0.2"}])
    add("dashboard_refresh", ("exported_at_utc",), [{"exported_at_utc": export_time}])

    e2_monthly = read_csv(ROOT / "reports/phase_e2_monthly.csv")
    evaluation_fields = ("scoring_month", "method", "capacity_label", "eligible_accounts",
                         "review_slots", "inactivity_cases", "inactive_captured", "precision",
                         "recall", "background_inactivity_prevalence")
    evaluation = []
    for row in e2_monthly:
        if row["method"] not in ("full_logistic_c0.1", "recency_rule"):
            continue
        for label, prefix in (("10%", "top_10pct"), ("20%", "top_20pct")):
            n = int(row["rows"])
            evaluation.append({"scoring_month": row["month"], "method": row["method"],
                               "capacity_label": label, "eligible_accounts": n,
                               "review_slots": row[prefix + "_reviewed"],
                               "inactivity_cases": round(float(row["inactivity_rate"]) * n),
                               "inactive_captured": row[prefix + "_found_inactive"],
                               "precision": row[prefix + "_precision"],
                               "recall": row[prefix + "_recall"],
                               "background_inactivity_prevalence": row["inactivity_rate"]})
    add("evaluation_review", evaluation_fields, evaluation)
    aggregate = read_csv(ROOT / "reports/phase_e2_aggregate.csv")
    probability_fields = ("method", "brier_repeat", "log_loss_repeat", "mean_predicted_repeat",
                          "observed_repeat_rate")
    probability = [{"method": row["method"], "brier_repeat": row["pooled_brier_repeat"],
                    "log_loss_repeat": row["pooled_log_loss_repeat"],
                    "mean_predicted_repeat": row["mean_predicted_repeat"],
                    "observed_repeat_rate": row["observed_repeat_rate"]}
                   for row in aggregate if row["method"] != "recency_rule"]
    add("evaluation_probability", probability_fields, probability)
    results = json.loads(E2_RESULTS.read_text(encoding="utf-8"))
    interval = results["paired_customer_cluster_bootstrap"]["recency_rule"]
    interval_fields = ("scope", "capacity_label", "selected_minus_recency",
                       "bootstrap_lower", "bootstrap_upper", "replicates")
    add("evaluation_interval", interval_fields,
        [{"scope": "All three historical-test months", "capacity_label": "10%",
          "selected_minus_recency": results["equal_month_primary_difference"],
          "bootstrap_lower": interval["percentile_2_5"],
          "bootstrap_upper": interval["percentile_97_5"], "replicates": interval["replicates"]}])

    run = {"created_at_utc": export_time,
           "export_folder": str(output_dir.relative_to(ROOT)),
           "phase_d_export_sha256": manifest["phase_d_export_sha256"],
           "phase_e2_manifest_sha256": sha256(E2_MANIFEST), "phase_e2_config_sha256": manifest["evaluation_config_sha256"],
           "governed_sql_sha256": sql_hashes, "tables": tables}
    manifest_path = output_dir / "export_manifest.json"
    manifest_path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    report = reconcile(sources, account_rows, by_month, evaluation, probability, results)
    report["export_manifest"] = str(manifest_path.relative_to(ROOT))
    report["export_manifest_sha256"] = sha256(manifest_path)
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Dashboard export: {len(tables)} tables in {output_dir}; {report['passed']} checks passed")
    if report["failed"]:
        raise RuntimeError(f"Dashboard reconciliation failed: {report['failed']} checks")


def reconcile(sources, accounts, by_month, evaluation, probability, e2_results):
    checks = []
    def check(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
    monthly = sources["monthly_performance"]
    for row in monthly:
        gross = Decimal(row["gross_sales"])
        credit = Decimal(row["credit_magnitude"])
        check(f"sales and coverage {row['month_start']}",
              gross - credit == Decimal(row["net_sales"])
              and Decimal(row["identified_gross_sales"])
                  + Decimal(row["unidentified_gross_sales"]) == gross
              and credit >= 0 and int(row["purchase_invoices"]) > 0,
              "gross minus positive credit equals net; identified plus unidentified equals gross")
    completeness = {row["month_start"]: row["complete_month"] for row in monthly}
    check("partial and complete December coverage",
          completeness["2011-12-01"] == "false" and completeness["2010-12-01"] == "true",
          "2011-12 excluded by default; canonical 2010-12 retained")
    cohort = sources["cohort_retention"]
    check("unobserved cohort cells blank",
          all((row["active_customers"] == "" and row["retention_rate"] == "")
              if row["observation_status"] != "complete" else True for row in cohort),
          "future and partial activity cells have no zero-filled outcome")
    check("cohort denominators",
          all(int(row["active_customers"]) <= int(row["cohort_size"])
              if row["observation_status"] == "complete" else True for row in cohort),
          "active count never exceeds original cohort size")
    check("review accounts exclude future labels", "repeat_purchase_60d" not in REVIEW_COLUMNS
          and len(accounts) == 6083 and len({(r["scoring_month"], r["customer_id"]) for r in accounts}) == 6083,
          "6,083 unique customer-month rows; no future outcome column")
    comparison = {row["month"]: row for row in read_csv(ROOT / "reports/phase_e2_comparison.csv")}
    for month, rows in by_month.items():
        selected = comparison[month]
        n = len(rows)
        check(f"review ranks and budgets {month}",
              [int(row["review_rank"]) for row in rows] == list(range(1, n + 1))
              and sum(row["in_top_10pct"] == "true" for row in rows) == review_budget(n, fraction=.1)
              and sum(row["in_top_20pct"] == "true" for row in rows) == review_budget(n, fraction=.2)
              and int(selected["review_budget"]) == review_budget(n, fraction=.1),
              "frozen score, ID tie rule, and floor budgets")
    selected_rows = [row for row in evaluation if row["method"] == "full_logistic_c0.1"
                     and row["capacity_label"] == "10%"]
    recency_rows = [row for row in evaluation if row["method"] == "recency_rule"
                    and row["capacity_label"] == "10%"]
    selected_equal = sum(float(row["precision"]) for row in selected_rows) / 3
    recency_equal = sum(float(row["precision"]) for row in recency_rows) / 3
    selected_pooled = sum(int(row["inactive_captured"]) for row in selected_rows) / sum(int(row["review_slots"]) for row in selected_rows)
    recency_pooled = sum(int(row["inactive_captured"]) for row in recency_rows) / sum(int(row["review_slots"]) for row in recency_rows)
    check("equal-month and pooled 10% precision",
          math.isclose(selected_equal, e2_results["equal_month_primary_selected"], abs_tol=1e-12)
          and math.isclose(recency_equal, e2_results["equal_month_primary_recency"], abs_tol=1e-12)
          and math.isclose(selected_equal - recency_equal, e2_results["equal_month_primary_difference"], abs_tol=1e-12)
          and math.isclose(selected_pooled, e2_results["pooled_selected_precision"], abs_tol=1e-12)
          and math.isclose(recency_pooled, e2_results["pooled_recency_precision"], abs_tol=1e-12),
          "computed from unrounded month rows; pooled uses 606 review slots")
    check("probability benchmark population",
          len(probability) == 3 and all(math.isclose(float(row["observed_repeat_rate"]),
              0.5551537070524413, abs_tol=1e-12) for row in probability),
          "same historical-test rows; recency rule has no invented probability")
    return {"passed": sum(item["passed"] for item in checks),
            "failed": sum(not item["passed"] for item in checks), "checks": checks,
            "headline": {"selected_equal_month_10pct": selected_equal,
                         "recency_equal_month_10pct": recency_equal,
                         "difference": selected_equal - recency_equal,
                         "selected_pooled_10pct": selected_pooled,
                         "recency_pooled_10pct": recency_pooled}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="data/processed/dashboard",
                        help="Local project folder for CSV exports (default: data/processed/dashboard)")
    arguments = parser.parse_args()
    export(guarded_output_dir(arguments.output_dir))
