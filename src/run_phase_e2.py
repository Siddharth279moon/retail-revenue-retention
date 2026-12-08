"""Evaluate frozen E1 pipelines once on the reserved historical test."""

import argparse
import csv
import json
import math
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")
os.environ.setdefault("MPLCONFIGDIR", str(Path(".local/matplotlib").resolve()))
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from phase_e1_metrics import calibration_rows, review_selection
from run_phase_e1 import paired_bootstrap, repeat_probability, save_csv, sha256, summarise_months, summary


CONFIG_PATH = Path("config/phase_e2_evaluation_v1.json")
REPORTS = Path("reports")
LOCAL = Path("data/processed/phase_e2")
INITIAL_MANIFEST = REPORTS / "phase_e2_manifest.json"


def read_config():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if config["version"] != "phase_e2_v1" or config["selected_candidate"] != "full_logistic_c0.1":
        raise RuntimeError("Expected the frozen E1-selected model and E2 contract")
    return config


def verify_inputs(config):
    for name, info in config["frozen_inputs"].items():
        path = Path(info["path"])
        if not path.exists() or sha256(path) != info["sha256"]:
            raise RuntimeError(f"Missing or changed frozen E2 input: {name} ({path})")
    d_manifest = json.loads(Path(config["phase_d_manifest"]).read_text(encoding="utf-8"))
    e1_manifest = json.loads(Path(config["phase_e1_model_manifest"]).read_text(encoding="utf-8"))
    e1_results = json.loads(Path(config["phase_e1_selection"]).read_text(encoding="utf-8"))
    d_split = json.loads(Path(config["phase_d_split_config"]).read_text(encoding="utf-8"))
    e1_plan = json.loads(Path(config["phase_e1_plan"]).read_text(encoding="utf-8"))
    for path, fingerprint in d_manifest["input_file_sha256"].items():
        if sha256(Path(path)) != fingerprint:
            raise RuntimeError(f"Phase D source or SQL fingerprint changed: {path}")
    source = json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))
    workbook = next(item["sha256"] for item in source["files"] if item["name"].endswith(".xlsx"))
    if workbook != d_manifest["workbook_sha256"] or workbook != config["workbook_sha256"]:
        raise RuntimeError("Active workbook fingerprint differs from frozen source")
    if (e1_manifest["plan_sha256"] != config["frozen_inputs"]["phase_e1_plan"]["sha256"] or
            e1_manifest["phase_d_manifest_sha256"] != config["frozen_inputs"]["phase_d_manifest"]["sha256"] or
            e1_manifest["phase_d_export_sha256"] != config["frozen_inputs"]["snapshot_export"]["sha256"]):
        raise RuntimeError("E1 model lineage differs from frozen Phase D inputs")
    if (e1_results["selected_candidate"] != config["selected_candidate"] or
            e1_results["selected_family"] != "full_logistic" or
            e1_results["selected_settings"] != {"C": 0.1}):
        raise RuntimeError("E2 model differs from E1 selection")
    if (e1_manifest["predictor_allowlist"] != config["predictor_allowlist"] or
            d_manifest["export_columns"] != config["expected_export_columns"] or
            d_manifest["export_rows"] != config["expected_export_rows"] or
            d_manifest["export_sha256"] != config["frozen_inputs"]["snapshot_export"]["sha256"]):
        raise RuntimeError("Predictor or Phase D export contract differs")
    if (d_split["train_months"] != config["train_months"] or
            d_split["validation_months"] != config["validation_months"] or
            d_split["test_months"] != config["test_months"] or
            e1_plan["predictor_allowlist"] != config["predictor_allowlist"]):
        raise RuntimeError("Split dates or predictor order differ from frozen plans")
    if (config["primary_metric"] != e1_plan["primary_metric"] or
            config["review_fractions"] != e1_plan["review_fractions"] or
            config["fixed_review_counts"] != e1_plan["fixed_review_counts"] or
            config["ranking_tie_break"] != e1_plan["ranking_tie_break"] or
            config["uncertainty"]["replicates"] != e1_plan["customer_cluster_bootstrap_replicates"] or
            config["uncertainty"]["random_seed"] != e1_plan["random_seed"] or
            config["calibration"]["bins"] != e1_plan["calibration_bins"]):
        raise RuntimeError("E2 metric or uncertainty definitions differ from frozen E1 plan")
    for candidate, key in ((config["selected_candidate"], "selected_model"),
                           (config["recency_logistic_candidate"], "recency_logistic_model")):
        artifact = e1_manifest["artifacts"].get(candidate)
        frozen = config["frozen_inputs"][key]
        if artifact is None or artifact["path"] != frozen["path"] or artifact["sha256"] != frozen["sha256"]:
            raise RuntimeError(f"Fitted {candidate} artifact differs from E1 manifest")
        if artifact["fit_split"] != "train" or artifact["fit_rows"] != 25578:
            raise RuntimeError(f"Fitted {candidate} has unexpected provenance")
    if (e1_manifest["fit_split"] != "train" or e1_manifest["fit_rows"] != 25578 or
            e1_manifest["test_rows_parsed"] != 0):
        raise RuntimeError("E1 fit provenance is inconsistent")
    validation_predictions = Path(e1_manifest["validation_predictions_path"])
    if sha256(validation_predictions) != e1_manifest["validation_predictions_sha256"]:
        raise RuntimeError("E1 constant-probability reference input changed")
    with validation_predictions.open(newline="", encoding="utf-8") as stream:
        constant = next(row for row in csv.DictReader(stream) if row["candidate_id"] == "constant")
    if not math.isclose(float(constant["repeat_probability"]), config["constant_repeat_probability"],
                        rel_tol=0, abs_tol=1e-15):
        raise RuntimeError("Frozen constant probability differs from E1 training-rate prediction")
    return d_manifest, e1_manifest


def load_test(config, d_manifest):
    export = Path(config["frozen_inputs"]["snapshot_export"]["path"])
    header = d_manifest["export_columns"]
    predictors = config["predictor_allowlist"]
    records = []
    with export.open("r", encoding="utf-8", newline="") as stream:
        actual_header = next(csv.reader([next(stream)]))
        if actual_header != header or set(header) != set(predictors) | {
                "split_name", "customer_id", "scoring_at", "repeat_purchase_60d"}:
            raise RuntimeError("Historical-test export schema differs from frozen predictor contract")
        for line in stream:
            if not line.startswith("test,"):
                continue
            record = dict(zip(header, next(csv.reader([line])), strict=True))
            month = record["scoring_at"][:10]
            if record["split_name"] != "test" or month not in config["test_months"]:
                raise RuntimeError("Unexpected test scoring date")
            if record["repeat_purchase_60d"] not in ("0", "1"):
                raise RuntimeError("Invalid test outcome")
            x = [float(record[name]) if record[name] else np.nan for name in predictors]
            if any(not np.isfinite(value) for index, value in enumerate(x)
                   if predictors[index] != "typical_purchase_gap_days"):
                raise RuntimeError("Unexpected unavailable predictor")
            records.append((record["customer_id"], month, int(record["repeat_purchase_60d"]), x))
    counts = {month: sum(row[1] == month for row in records) for month in config["test_months"]}
    if counts != config["expected_test_rows_by_month"] or len(records) != config["expected_test_rows"]:
        raise RuntimeError(f"Historical-test row counts changed: {counts}")
    if len({(row[0], row[1]) for row in records}) != len(records):
        raise RuntimeError("Duplicate customer/scoring-month key in historical test")
    data = {
        "ids": np.asarray([row[0] for row in records], dtype=str),
        "months": np.asarray([row[1] for row in records], dtype=str),
        "y": np.asarray([row[2] for row in records], dtype=int),
        "X": np.asarray([row[3] for row in records], dtype=float),
    }
    return data


def load_frozen_models(config):
    selected = joblib.load(config["frozen_inputs"]["selected_model"]["path"])
    recency = joblib.load(config["frozen_inputs"]["recency_logistic_model"]["path"])
    if selected.classes_.tolist() != [0, 1] or recency.classes_.tolist() != [0, 1]:
        raise RuntimeError("Unexpected class mapping in fitted pipelines")
    estimator = selected.named_steps["model"]
    prep = selected.named_steps["prepare"]
    if (estimator.C != 0.1 or estimator.max_iter != 1000 or estimator.random_state != 2026 or
            estimator.class_weight is not None or prep.n_features_in_ != 13 or prep.remainder != "drop"):
        raise RuntimeError("Selected pipeline does not match frozen E1 configuration")
    if recency.named_steps["scale"].n_features_in_ != 1 or recency.named_steps["model"].C != 0.1:
        raise RuntimeError("Recency-only logistic benchmark differs from E1")
    return selected, recency


def output_paths(reproduce=False):
    if reproduce:
        if not INITIAL_MANIFEST.exists():
            raise RuntimeError("No initial historical-test evaluation exists to reproduce")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
        report_dir = REPORTS / "phase_e2_reproductions" / stamp
        local_dir = LOCAL / "reproductions" / stamp
        figure_dir = report_dir
        manifest_path = report_dir / "manifest.json"
    else:
        report_dir, local_dir, figure_dir = REPORTS, LOCAL, REPORTS / "figures"
        manifest_path = INITIAL_MANIFEST
        first_paths = [manifest_path, report_dir / "phase_e2_monthly.csv",
                       report_dir / "phase_e2_aggregate.csv", report_dir / "phase_e2_calibration.csv",
                       report_dir / "phase_e2_comparison.csv", report_dir / "phase_e2_results.json",
                       figure_dir / "phase_e2_calibration.png",
                       figure_dir / "phase_e2_review_precision.png",
                       local_dir / "test_predictions.csv"]
        existing = [str(path) for path in first_paths if path.exists()]
        if existing:
            raise RuntimeError("Initial historical-test outputs already exist; use --reproduce to make a separately labeled run: "
                               + ", ".join(existing))
    report_dir.mkdir(parents=True, exist_ok=True)
    local_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)
    return report_dir, local_dir, figure_dir, manifest_path


def write_calibration(data, probabilities, config, report_dir, figure_dir):
    names = [config["selected_candidate"], config["recency_logistic_candidate"], "constant"]
    all_rows = []
    for name in names:
        for item in calibration_rows(data["y"], probabilities[name], config["calibration"]["bins"]):
            all_rows.append({"method": name, **item})
    save_csv(report_dir / "phase_e2_calibration.csv", all_rows)

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), sharex=True, sharey=True)
    for ax, name in zip(axes, names):
        series = [row for row in all_rows if row["method"] == name]
        counts = [row["count"] for row in series]
        count_label = f"n={counts[0]}" if len(counts) == 1 else f"n={min(counts)}–{max(counts)} per bin"
        ax.plot([0, 1], [0, 1], "--", color="0.55", linewidth=1)
        ax.plot([row["mean_predicted_repeat"] for row in series],
                [row["observed_repeat_rate"] for row in series], marker="o", linewidth=1.5)
        ax.set(title=name.replace("_", " ") + "\n" + count_label, xlim=(0, 1), ylim=(0, 1))
    fig.supxlabel("Mean predicted repeat-purchase probability")
    fig.supylabel("Observed repeat-purchase share")
    fig.suptitle("Historical-test calibration; fixed E1 equal-count bin procedure")
    fig.tight_layout()
    fig.savefig(figure_dir / "phase_e2_calibration.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def write_review_figure(comparison, config, figure_dir):
    months = config["test_months"]
    x = np.arange(len(months))
    selected = [next(row["selected_precision"] for row in comparison if row["month"] == month)
                for month in months]
    recency = [next(row["recency_precision"] for row in comparison if row["month"] == month)
               for month in months]
    background = [next(row["observed_inactivity_prevalence"] for row in comparison if row["month"] == month)
                  for month in months]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(x - .18, recency, width=.34, label="Recency rule")
    ax.bar(x + .18, selected, width=.34, label="Frozen full logistic")
    ax.plot(x, background, marker="o", linestyle="--", color="0.25", label="Background inactivity")
    ax.set(title="Historical-test inactivity precision at the top 10% review budget",
           ylabel="Precision / prevalence", ylim=(0, 1), xticks=x,
           xticklabels=[month[:7] for month in months])
    ax.legend()
    fig.tight_layout()
    fig.savefig(figure_dir / "phase_e2_review_precision.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def evaluate(config, reproduce=False):
    d_manifest, e1_manifest = verify_inputs(config)
    report_dir, local_dir, figure_dir, run_manifest = output_paths(reproduce)
    data = load_test(config, d_manifest)
    selected_model, recency_model = load_frozen_models(config)
    selected_p = repeat_probability(selected_model, data["X"])
    recency_p = repeat_probability(recency_model, data["X"][:, :1])
    constant_p = np.full(len(data["y"]), config["constant_repeat_probability"])
    methods = [config["selected_candidate"], "recency_rule",
               config["recency_logistic_candidate"], "constant"]
    probabilities = {config["selected_candidate"]: selected_p,
                     config["recency_logistic_candidate"]: recency_p,
                     "constant": constant_p}
    scores = {config["selected_candidate"]: 1 - selected_p,
              "recency_rule": data["X"][:, 0],
              config["recency_logistic_candidate"]: 1 - recency_p,
              "constant": 1 - constant_p}

    monthly = []
    aggregate = []
    predictions = []
    for method in methods:
        p = probabilities.get(method)
        month_results = summarise_months(data, scores[method], p)
        overall = summary(data, scores[method], p, month_results)
        for row in month_results:
            month_mask = data["months"] == row["month"]
            month_row = {"method": method, **row,
                         "reviewed_that_purchased": row["top_10pct_reviewed"] - row["top_10pct_found_inactive"],
                         "precision_divided_by_inactivity_prevalence":
                             row["top_10pct_precision"] / row["inactivity_rate"],
                         "mean_predicted_repeat": "" if p is None else float(p[month_mask].mean())}
            if method == "constant":
                for key in list(month_row):
                    if key.startswith("top_") or key in ("reviewed_that_purchased",
                            "precision_divided_by_inactivity_prevalence", "average_precision_repeat",
                            "average_precision_inactivity"):
                        month_row[key] = ""
            monthly.append(month_row)
        overall_row = {"method": method, **overall,
                       "observed_repeat_rate": float(data["y"].mean()),
                       "mean_predicted_repeat": "" if p is None else float(p.mean())}
        if method == "constant":
            for key in list(overall_row):
                if "top_" in key or "average_precision" in key:
                    overall_row[key] = ""
        aggregate.append(overall_row)
        for index in range(len(data["y"])):
            predictions.append({"method": method, "customer_id": data["ids"][index],
                                "scoring_at": data["months"][index],
                                "repeat_purchase_60d": int(data["y"][index]),
                                "repeat_purchase_probability": "" if p is None else float(p[index]),
                                "inactivity_probability": "" if p is None else float(1 - p[index]),
                                "inactivity_rank_score": float(scores[method][index])})

    selected_months = {row["month"]: row for row in monthly if row["method"] == config["selected_candidate"]}
    recency_months = {row["month"]: row for row in monthly if row["method"] == "recency_rule"}
    comparison = []
    for month in config["test_months"]:
        selected = selected_months[month]
        recency = recency_months[month]
        comparison.append({
            "month": month, "eligible_accounts": selected["rows"],
            "observed_inactivity_prevalence": selected["inactivity_rate"],
            "review_budget": selected["top_10pct_reviewed"],
            "selected_true_inactivity_captured": selected["top_10pct_found_inactive"],
            "selected_reviewed_that_purchased": selected["reviewed_that_purchased"],
            "selected_precision": selected["top_10pct_precision"],
            "selected_recall": selected["top_10pct_recall"],
            "recency_true_inactivity_captured": recency["top_10pct_found_inactive"],
            "recency_precision": recency["top_10pct_precision"],
            "precision_difference": selected["top_10pct_precision"] - recency["top_10pct_precision"],
            "selected_precision_divided_by_prevalence":
                selected["precision_divided_by_inactivity_prevalence"],
        })
    bootstrap_plan = {"random_seed": config["uncertainty"]["random_seed"],
                      "customer_cluster_bootstrap_replicates": config["uncertainty"]["replicates"]}
    bootstrap = paired_bootstrap(data, scores, config["selected_candidate"],
                                 config["recency_logistic_candidate"], bootstrap_plan)
    selected_aggregate = next(row for row in aggregate if row["method"] == config["selected_candidate"])
    recency_aggregate = next(row for row in aggregate if row["method"] == "recency_rule")
    result = {
        "selected_candidate": config["selected_candidate"],
        "equal_month_primary_selected": selected_aggregate["equal_month_top_10pct_precision"],
        "equal_month_primary_recency": recency_aggregate["equal_month_top_10pct_precision"],
        "equal_month_primary_difference": selected_aggregate["equal_month_top_10pct_precision"]
            - recency_aggregate["equal_month_top_10pct_precision"],
        "pooled_selected_precision": selected_aggregate["pooled_top_10pct_precision"],
        "pooled_recency_precision": recency_aggregate["pooled_top_10pct_precision"],
        "paired_customer_cluster_bootstrap": bootstrap,
        "historical_test_rows": len(data["y"]),
        "scoring_months": config["test_months"],
    }
    save_csv(report_dir / "phase_e2_monthly.csv", monthly)
    save_csv(report_dir / "phase_e2_aggregate.csv", aggregate)
    save_csv(report_dir / "phase_e2_comparison.csv", comparison)
    save_csv(local_dir / "test_predictions.csv", predictions)
    write_calibration(data, probabilities, config, report_dir, figure_dir)
    write_review_figure(comparison, config, figure_dir)
    (report_dir / "phase_e2_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    outputs = [report_dir / name for name in ("phase_e2_monthly.csv", "phase_e2_aggregate.csv",
               "phase_e2_comparison.csv", "phase_e2_calibration.csv", "phase_e2_results.json")]
    outputs += [figure_dir / "phase_e2_calibration.png", figure_dir / "phase_e2_review_precision.png",
                local_dir / "test_predictions.csv"]
    manifest = {
        "kind": "reproduction" if reproduce else "initial_historical_test_evaluation",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "reproduction_of_manifest_sha256": sha256(INITIAL_MANIFEST) if reproduce else None,
        "evaluation_config_path": CONFIG_PATH.as_posix(),
        "evaluation_config_sha256": sha256(CONFIG_PATH),
        "selected_artifact_sha256": config["frozen_inputs"]["selected_model"]["sha256"],
        "recency_logistic_artifact_sha256": config["frozen_inputs"]["recency_logistic_model"]["sha256"],
        "phase_d_export_sha256": d_manifest["export_sha256"],
        "phase_e1_fit_split": e1_manifest["fit_split"],
        "phase_e1_fit_rows": e1_manifest["fit_rows"],
        "code_sha256": {name: sha256(Path(info["path"])) for name, info in
                        config["frozen_inputs"].items() if name.endswith("_code")},
        "test_rows": len(data["y"]),
        "outputs_sha256": {path.as_posix(): sha256(path) for path in outputs},
    }
    run_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{manifest['kind']}: {len(data['y'])} test snapshots; equal-month selected precision "
          f"{result['equal_month_primary_selected']:.4f}; recency {result['equal_month_primary_recency']:.4f}")
    print(f"Wrote manifest {run_manifest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reproduce", action="store_true",
                        help="Write a separately labeled reproduction; never overwrite initial results")
    arguments = parser.parse_args()
    evaluate(read_config(), reproduce=arguments.reproduce)
