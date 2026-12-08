"""Check Phase E1 split isolation, preprocessing, ranking, and saved models."""

import csv
import json
import math
from pathlib import Path

import joblib
import numpy as np

from phase_e1_metrics import month_metrics, review_budget
from run_phase_e1 import (EXPORT_PATH, LOCAL, PLAN_PATH, REPORTS, SPLIT_PATH,
                          load_contract, load_train_validation, repeat_probability, sha256)


checks = []


def check(name, passed, detail=""):
    checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})


def csv_rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def close(a, b, tolerance=1e-10):
    return math.isclose(float(a), float(b), rel_tol=tolerance, abs_tol=tolerance)


def run():
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    input_manifest, split_config = load_contract(plan)
    datasets, skipped_test = load_train_validation(plan, input_manifest, split_config)
    training, validation = datasets["train"], datasets["validation"]
    model_manifest = json.loads((REPORTS / "phase_e1_model_manifest.json").read_text(encoding="utf-8"))
    results = json.loads((REPORTS / "phase_e1_results.json").read_text(encoding="utf-8"))
    comparison = csv_rows(REPORTS / "phase_e1_comparison.csv")
    monthly = csv_rows(REPORTS / "phase_e1_monthly.csv")
    predictions = csv_rows(LOCAL / "validation_predictions.csv")
    candidate_ids = {row["candidate_id"] for row in comparison}

    check("Phase D export and source fingerprints verified", sha256(EXPORT_PATH) ==
          model_manifest["phase_d_export_sha256"] and
          sha256(Path(plan["input_manifest"])) == model_manifest["phase_d_manifest_sha256"],
          "workbook and policy files are also checked by the loader")
    check("frozen E1 plan and implementation fingerprints verified",
          sha256(PLAN_PATH) == model_manifest["plan_sha256"] and
          sha256(Path("src/run_phase_e1.py")) == model_manifest["runner_sha256"] and
          sha256(Path("src/phase_e1_metrics.py")) == model_manifest["metrics_sha256"] and
          sha256(Path("requirements.lock.txt")) == model_manifest["requirements_lock_sha256"],
          "plan, runner, metrics, dependency lock")
    check("reserved test rows skipped before feature/label parsing",
          skipped_test == 6083 and model_manifest["test_rows_parsed"] == 0 and
          model_manifest["fit_rows"] == len(training["y"]) == 25578 and
          model_manifest["validation_rows"] == len(validation["y"]) == 3846,
          "25,578 training, 3,846 validation, 6,083 skipped test rows")
    check("only frozen validation months reach reported predictions and metrics",
          {row["scoring_at"] for row in predictions} == set(split_config["validation_months"])
          and {row["month"] for row in monthly} == set(split_config["validation_months"])
          and len(predictions) == len(candidate_ids) * len(validation["y"]),
          f"{len(candidate_ids)} methods × {len(validation['y'])} validation rows")
    check("explicit predictor allowlist excludes keys, split, and label",
          model_manifest["predictor_allowlist"] == plan["predictor_allowlist"] and
          training["X"].shape[1] == validation["X"].shape[1] == 13 and
          not ({"customer_id", "scoring_at", "split_name", "repeat_purchase_60d"}
               & set(plan["predictor_allowlist"])),
          "13 SQL-defined predictors only")
    check("comparison covers the complete frozen candidate set",
          len(comparison) == 11 and len(candidate_ids) == 11 and
          len(monthly) == 2 * len(candidate_ids), "constant, recency, 6 logistic, 3 boosting")
    check("probability methods have valid scores and recency has no invented probability",
          all(row["repeat_probability"] == "" if row["candidate_id"] == "recency_rule" else
              0 <= float(row["repeat_probability"]) <= 1 and
              close(float(row["inactivity_score"]) + float(row["repeat_probability"]), 1)
              for row in predictions), "inactivity = 1 − repeat probability where defined")
    check("recency rule has no Brier or log-loss value",
          all(not row["pooled_brier_repeat"] and not row["pooled_log_loss_repeat"]
              for row in comparison if row["candidate_id"] == "recency_rule"),
          "ranking-only method")
    check("constant baseline uses training repeat rate",
          all(close(row["repeat_probability"], training["y"].mean())
              for row in predictions if row["candidate_id"] == "constant"),
          "no validation-fitted base rate")

    artifact_ok = all(sha256(Path(info["path"])) == info["sha256"]
                      and info["fit_split"] == "train" and info["fit_rows"] == len(training["y"])
                      for info in model_manifest["artifacts"].values())
    check("all fitted artifacts have intact hashes and training-only provenance",
          artifact_ok and len(model_manifest["artifacts"]) == 9, "3 recency logistic, 3 full logistic, 3 boosting")
    recency_model = joblib.load(model_manifest["artifacts"]["recency_logistic_c0.1"]["path"])
    check("recency logistic scaling fitted on training only",
          recency_model.named_steps["scale"].n_features_in_ == 1 and
          close(recency_model.named_steps["scale"].mean_[0], training["X"][:, 0].mean()),
          "one allowed recency predictor")
    full_model = joblib.load(model_manifest["artifacts"]["full_logistic_c0.1"]["path"])
    prepare = full_model.named_steps["prepare"]
    gap_index = plan["predictor_allowlist"].index("typical_purchase_gap_days")
    log_indices = [i for i in range(13) if i != gap_index]
    log_scaler = prepare.named_transformers_["log_scaled"].named_steps["scale"]
    gap_imputer = prepare.named_transformers_["gap_and_availability"].named_steps["impute"]
    check("full logistic scaling and gap imputation use training only",
          prepare.n_features_in_ == 13 and prepare.remainder == "drop" and
          np.allclose(log_scaler.mean_, np.log1p(training["X"][:, log_indices]).mean(axis=0)) and
          close(gap_imputer.statistics_[0], np.nanmedian(training["X"][:, gap_index])) and
          gap_imputer.indicator_.features_.tolist() == [0],
          "log1p+scale, training median gap, missing indicator")
    boosting = joblib.load(model_manifest["artifacts"]["hist_gradient_boosting_1"]["path"])
    check("boosting uses frozen predictors and native missing-value handling",
          boosting.named_steps["model"].n_features_in_ == 13 and
          boosting.named_steps["model"].early_stopping is False,
          "fixed iteration budget; no imputation or class weights")

    saved_selected = model_manifest["artifacts"][results["selected_candidate"]]
    selected_model = joblib.load(saved_selected["path"])
    saved_rows = [row for row in predictions if row["candidate_id"] == results["selected_candidate"]]
    loaded_prob = repeat_probability(selected_model, validation["X"])
    check("saved and loaded selected model reproduces validation probabilities",
          len(saved_rows) == len(loaded_prob) and
          np.allclose(loaded_prob, [float(row["repeat_probability"]) for row in saved_rows],
                      rtol=0, atol=1e-12),
          results["selected_candidate"])
    check("class 1 mapping is repeat purchase", selected_model.classes_.tolist() == [0, 1],
          "inactivity score is one minus class-1 probability")

    for month in split_config["validation_months"]:
        n = int(np.sum(validation["months"] == month))
        target = [row for row in monthly if row["candidate_id"] == results["selected_candidate"]
                  and row["month"] == month][0]
        check(f"{month} review budgets and precision reproduce",
              int(float(target["top_10pct_reviewed"])) == review_budget(n, fraction=.1)
              and int(float(target["top_20pct_reviewed"])) == review_budget(n, fraction=.2)
              and int(float(target["top_100_reviewed"])) == 100
              and int(float(target["top_500_reviewed"])) == 500
              and close(target["top_10pct_precision"],
                        month_metrics(validation["y"][validation["months"] == month],
                          1 - loaded_prob[validation["months"] == month],
                          validation["ids"][validation["months"] == month],
                          loaded_prob[validation["months"] == month])["top_10pct_precision"]),
              f"n={n}; top 10% floor budget={review_budget(n, fraction=.1)}")
    check("equal-month primary metric matches monthly rows",
          close(results["selected_primary"], np.mean([
              float(row["top_10pct_precision"]) for row in monthly
              if row["candidate_id"] == results["selected_candidate"]])) and
          close(results["selected_primary"], next(float(row["equal_month_top_10pct_precision"])
              for row in comparison if row["candidate_id"] == results["selected_candidate"])),
          "May and June weighted equally")

    failed = [item for item in checks if not item["passed"]]
    report = {"passed": len(checks) - len(failed), "failed": len(failed), "checks": checks}
    (REPORTS / "phase_e1_checks.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    lines = ["# Phase E1 verification", "", f"Passed: {report['passed']}; failed: {report['failed']}.", ""]
    lines.extend(f"- {'PASS' if item['passed'] else 'FAIL'} — {item['name']}: {item['detail']}" for item in checks)
    (REPORTS / "phase_e1_checks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Phase E1 checks: {report['passed']} passed, {report['failed']} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
