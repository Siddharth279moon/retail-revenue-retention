"""Verify the preserved initial E2 result from saved predictions, without rescoring."""

import ast
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np

from phase_e1_metrics import calibration_rows, month_metrics, review_budget
from run_phase_e1 import sha256
from run_phase_e2 import CONFIG_PATH, INITIAL_MANIFEST, load_test, output_paths, read_config, verify_inputs


REPORTS = Path("reports")
PREDICTIONS = Path("data/processed/phase_e2/test_predictions.csv")
checks = []


def check(name, passed, detail=""):
    checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def close(first, second):
    return math.isclose(float(first), float(second), rel_tol=1e-12, abs_tol=1e-12)


def run():
    config = read_config()
    d_manifest, e1_manifest = verify_inputs(config)
    initial = json.loads(INITIAL_MANIFEST.read_text(encoding="utf-8"))
    monthly = read_csv(REPORTS / "phase_e2_monthly.csv")
    aggregate = read_csv(REPORTS / "phase_e2_aggregate.csv")
    comparison = read_csv(REPORTS / "phase_e2_comparison.csv")
    predictions = read_csv(PREDICTIONS)
    calibration = read_csv(REPORTS / "phase_e2_calibration.csv")
    results = json.loads((REPORTS / "phase_e2_results.json").read_text(encoding="utf-8"))

    check("initial run is preserved with frozen config", initial["kind"] ==
          "initial_historical_test_evaluation" and initial["reproduction_of_manifest_sha256"] is None
          and initial["evaluation_config_sha256"] == sha256(CONFIG_PATH),
          initial["completed_at_utc"])
    try:
        output_paths(reproduce=False)
        overwrite_guard = False
    except RuntimeError as error:
        overwrite_guard = "already exist" in str(error)
    check("a second initial run refuses to overwrite first outputs", overwrite_guard,
          "separate --reproduce destination is required")
    check("all initial output fingerprints match run manifest",
          all(Path(path).exists() and sha256(Path(path)) == fingerprint
              for path, fingerprint in initial["outputs_sha256"].items()),
          f"{len(initial['outputs_sha256'])} output artifacts")
    check("frozen model and export artifacts remain unchanged",
          initial["selected_artifact_sha256"] == config["frozen_inputs"]["selected_model"]["sha256"]
          and initial["recency_logistic_artifact_sha256"] ==
              config["frozen_inputs"]["recency_logistic_model"]["sha256"]
          and initial["phase_d_export_sha256"] == d_manifest["export_sha256"],
          "E1 training-fitted pipelines and Phase D export")
    tree = ast.parse(Path("src/run_phase_e2.py").read_text(encoding="utf-8"))
    fitted_calls = [node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in {"fit", "fit_transform", "partial_fit"}]
    check("E2 runner has no estimator or preprocessing fitting call", not fitted_calls,
          fitted_calls)
    selected_model = joblib.load(config["frozen_inputs"]["selected_model"]["path"])
    recency_model = joblib.load(config["frozen_inputs"]["recency_logistic_model"]["path"])
    check("saved probability class 1 means repeat purchase",
          selected_model.classes_.tolist() == recency_model.classes_.tolist() == [0, 1],
          "inactivity probability = 1 − class-1 probability")

    expected_methods = {config["selected_candidate"], "recency_rule",
                        config["recency_logistic_candidate"], "constant"}
    groups = defaultdict(dict)
    duplicate_prediction_keys = 0
    for row in predictions:
        key = (row["customer_id"], row["scoring_at"])
        method = row["method"]
        if key in groups[method]:
            duplicate_prediction_keys += 1
        groups[method][key] = row
    keys = set(groups[config["selected_candidate"]])
    check("only the four predeclared comparisons were evaluated",
          set(groups) == expected_methods and len(predictions) == 4 * 6083 and
          not duplicate_prediction_keys and all(set(groups[method]) == keys for method in expected_methods),
          "no boosting or replacement candidate")
    test = load_test(config, d_manifest)
    test_keys = {(customer, month) for customer, month in zip(test["ids"], test["months"])}
    check("identical frozen test population and labels for each method",
          keys == test_keys and all(int(groups[method][key]["repeat_purchase_60d"]) ==
          int(test["y"][index]) for method in expected_methods
          for index, key in enumerate(zip(test["ids"], test["months"]))),
          "6,083 unique customer-month keys")
    check("all probability directions and ranges are valid",
          all((row["repeat_purchase_probability"] == "" and row["inactivity_probability"] == "")
              if row["method"] == "recency_rule" else
              (0 <= float(row["repeat_purchase_probability"]) <= 1 and
               close(float(row["repeat_purchase_probability"]) + float(row["inactivity_probability"]), 1)
               and close(row["inactivity_rank_score"], row["inactivity_probability"]))
              for row in predictions), "ranking rule has no invented probability")
    check("recency scores and constant training probability are frozen",
          all(close(groups["recency_rule"][(customer, month)]["inactivity_rank_score"],
                    test["X"][index, 0]) and
              close(groups["constant"][(customer, month)]["repeat_purchase_probability"],
                    config["constant_repeat_probability"])
              for index, (customer, month) in enumerate(zip(test["ids"], test["months"]))),
          "descending historical recency and E1 training rate")
    check("constant baseline has no review ranking claim",
          all(row["top_10pct_precision"] == "" and row["top_20pct_precision"] == ""
              for row in monthly if row["method"] == "constant") and
          all(row["equal_month_top_10pct_precision"] == "" for row in aggregate
              if row["method"] == "constant"), "probability-quality reference only")

    arithmetic_ok = True
    calibration_ok = True
    for method in expected_methods:
        rows_by_key = groups[method]
        ordered = [rows_by_key[key] for key in zip(test["ids"], test["months"])]
        scores = np.asarray([float(row["inactivity_rank_score"]) for row in ordered])
        probabilities = None if method == "recency_rule" else np.asarray(
            [float(row["repeat_purchase_probability"]) for row in ordered])
        aggregate_row = next(row for row in aggregate if row["method"] == method)
        for month in config["test_months"]:
            mask = test["months"] == month
            report = next(row for row in monthly if row["method"] == method and row["month"] == month)
            calculated = month_metrics(test["y"][mask], scores[mask], test["ids"][mask],
                                       None if probabilities is None else probabilities[mask])
            if int(report["rows"]) != int(mask.sum()) or not close(report["inactivity_rate"], calculated["inactivity_rate"]):
                arithmetic_ok = False
            if method != "constant":
                for field in ("top_10pct_precision", "top_10pct_recall", "top_20pct_precision",
                              "top_20pct_recall", "top_100_precision", "top_500_precision"):
                    arithmetic_ok &= close(report[field], calculated[field])
                arithmetic_ok &= int(report["top_10pct_reviewed"]) == review_budget(int(mask.sum()), fraction=.1)
                arithmetic_ok &= (int(report["top_10pct_found_inactive"]) +
                    int(report["reviewed_that_purchased"]) == int(report["top_10pct_reviewed"]))
                arithmetic_ok &= close(report["precision_divided_by_inactivity_prevalence"],
                                       calculated["top_10pct_precision"] / calculated["inactivity_rate"])
            if probabilities is not None:
                arithmetic_ok &= close(report["brier_repeat"], calculated["brier_repeat"])
                arithmetic_ok &= close(report["log_loss_repeat"], calculated["log_loss_repeat"])
                arithmetic_ok &= close(report["mean_predicted_repeat"], probabilities[mask].mean())
        if probabilities is not None:
            expected_bins = calibration_rows(test["y"], probabilities, config["calibration"]["bins"])
            reported_bins = [row for row in calibration if row["method"] == method]
            calibration_ok &= len(expected_bins) == len(reported_bins)
            for expected, reported in zip(expected_bins, reported_bins):
                calibration_ok &= int(reported["count"]) == expected["count"]
                calibration_ok &= close(reported["mean_predicted_repeat"], expected["mean_predicted_repeat"])
                calibration_ok &= close(reported["observed_repeat_rate"], expected["observed_repeat_rate"])
            arithmetic_ok &= close(aggregate_row["mean_predicted_repeat"], probabilities.mean())
            arithmetic_ok &= close(aggregate_row["observed_repeat_rate"], test["y"].mean())
    check("per-month and probability metric arithmetic matches stored predictions", arithmetic_ok,
          "top-10/top-20/top-100/top-500, prevalence, recall, Brier, log loss")
    check("calibration bins use the frozen equal-count procedure", calibration_ok,
          "10 bins for fitted probabilities; one for constant")

    comparison_ok = len(comparison) == 3
    for row in comparison:
        month = row["month"]
        selected = next(item for item in monthly if item["method"] == config["selected_candidate"]
                        and item["month"] == month)
        recency = next(item for item in monthly if item["method"] == "recency_rule"
                       and item["month"] == month)
        comparison_ok &= (int(row["eligible_accounts"]) == int(selected["rows"])
                          and int(row["review_budget"]) == int(selected["top_10pct_reviewed"])
                          and close(row["precision_difference"],
                                    float(selected["top_10pct_precision"]) - float(recency["top_10pct_precision"])))
    selected_primary = np.mean([float(row["selected_precision"]) for row in comparison])
    recency_primary = np.mean([float(row["recency_precision"]) for row in comparison])
    comparison_ok &= close(results["equal_month_primary_selected"], selected_primary)
    comparison_ok &= close(results["equal_month_primary_recency"], recency_primary)
    comparison_ok &= close(results["equal_month_primary_difference"], selected_primary - recency_primary)
    check("monthly comparison and equal-month primary arithmetic reconcile", comparison_ok,
          "three equally weighted scoring months")
    bootstrap = results["paired_customer_cluster_bootstrap"]["recency_rule"]
    check("paired customer-cluster interval uses fixed E1 replicate count",
          bootstrap["replicates"] == config["uncertainty"]["replicates"] == 400
          and bootstrap["percentile_2_5"] <= bootstrap["difference_mean"] <= bootstrap["percentile_97_5"],
          "all sampled customer-month rows remain clustered in reused E1 implementation")
    check("no production or new fitted model artifact was created",
          not list(Path("data/processed/phase_e2").glob("*.joblib")),
          "only ignored row-level test predictions")

    failed = [item for item in checks if not item["passed"]]
    result = {"passed": len(checks) - len(failed), "failed": len(failed), "checks": checks}
    (REPORTS / "phase_e2_checks.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    lines = ["# Phase E2 verification", "", f"Passed: {result['passed']}; failed: {result['failed']}.", ""]
    lines.extend(f"- {'PASS' if item['passed'] else 'FAIL'} — {item['name']}: {item['detail']}" for item in checks)
    (REPORTS / "phase_e2_checks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Phase E2 checks: {result['passed']} passed, {result['failed']} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
