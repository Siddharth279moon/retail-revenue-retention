"""Compare frozen Phase E1 methods on training and validation only."""

import csv
import hashlib
import json
import math
import os
from collections import defaultdict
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
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from phase_e1_metrics import calibration_rows, month_metrics, review_selection


PLAN_PATH = Path("config/phase_e1_evaluation_v1.json")
SPLIT_PATH = Path("config/phase_d_splits_v1.json")
EXPORT_PATH = Path("data/processed/phase_d_model_export.csv")
REPORTS = Path("reports")
LOCAL = Path("data/processed/phase_e1")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows for {path}")
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_contract(plan):
    manifest = json.loads(Path(plan["input_manifest"]).read_text(encoding="utf-8"))
    if sha256(EXPORT_PATH) != manifest["export_sha256"]:
        raise RuntimeError("Phase D export does not match its manifest")
    for path, fingerprint in manifest["input_file_sha256"].items():
        if sha256(Path(path)) != fingerprint:
            raise RuntimeError(f"Phase D input fingerprint changed: {path}")
    source = json.loads(Path("docs/source_manifest.json").read_text(encoding="utf-8"))
    workbook = next(item["sha256"] for item in source["files"] if item["name"].endswith(".xlsx"))
    if workbook != manifest["workbook_sha256"]:
        raise RuntimeError("Active workbook fingerprint differs from Phase D manifest")
    split_config = json.loads(SPLIT_PATH.read_text(encoding="utf-8"))
    if split_config["version"] != manifest["config_version"]:
        raise RuntimeError("Frozen Phase D split version differs from manifest")
    return manifest, split_config


def load_train_validation(plan, manifest, split_config):
    predictors = plan["predictor_allowlist"]
    required = {"split_name", "customer_id", "scoring_at", plan["target"], *predictors}
    allowed_dates = {
        "train": set(split_config["train_months"]),
        "validation": set(split_config["validation_months"]),
    }
    rows = {"train": [], "validation": []}
    skipped_test = 0
    with EXPORT_PATH.open("r", encoding="utf-8", newline="") as stream:
        header_line = next(stream)
        header = next(csv.reader([header_line]))
        if header != manifest["export_columns"] or set(header) != required:
            raise RuntimeError("Export columns differ from manifest or predictor contract")
        for line in stream:
            # Source CSV contains only scalar fields. Skip reserved rows before
            # parsing features or labels into the model-selection process.
            if line.startswith("test,"):
                skipped_test += 1
                continue
            fields = next(csv.reader([line]))
            record = dict(zip(header, fields, strict=True))
            split = record["split_name"]
            if split not in rows or record["scoring_at"][:10] not in allowed_dates[split]:
                raise RuntimeError("Unexpected non-test split or scoring date")
            if record[plan["target"]] not in ("0", "1"):
                raise RuntimeError("Invalid training or validation label")
            features = [float(record[name]) if record[name] else np.nan for name in predictors]
            if any(not np.isfinite(value) for name, value in zip(predictors, features)
                   if name != "typical_purchase_gap_days"):
                raise RuntimeError("Unexpected unavailable feature")
            rows[split].append((record["customer_id"], record["scoring_at"][:10],
                                int(record[plan["target"]]), features))
    if (len(rows["train"]), len(rows["validation"]), skipped_test) != (25578, 3846, 6083):
        raise RuntimeError("Frozen split row counts changed")
    arrays = {}
    for split in rows:
        data = rows[split]
        arrays[split] = {
            "ids": np.asarray([row[0] for row in data], dtype=str),
            "months": np.asarray([row[1] for row in data], dtype=str),
            "y": np.asarray([row[2] for row in data], dtype=int),
            "X": np.asarray([row[3] for row in data], dtype=float),
        }
    return arrays, skipped_test


def full_logistic_pipeline(predictors, c_value, seed):
    gap_index = predictors.index("typical_purchase_gap_days")
    log_indices = [index for index in range(len(predictors)) if index != gap_index]
    transform = ColumnTransformer([
        ("log_scaled", Pipeline([
            ("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
            ("scale", StandardScaler()),
        ]), log_indices),
        ("gap_and_availability", Pipeline([
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]), [gap_index]),
    ], remainder="drop")
    return Pipeline([("prepare", transform),
                     ("model", LogisticRegression(C=c_value, max_iter=1000, random_state=seed))])


def recency_logistic_pipeline(c_value, seed):
    return Pipeline([("scale", StandardScaler()),
                     ("model", LogisticRegression(C=c_value, max_iter=1000, random_state=seed))])


def candidates(plan):
    yield "constant", "constant_probability", {}, None
    yield "recency_rule", "recency_rule", {}, None
    for c in plan["recency_logistic_c"]:
        yield f"recency_logistic_c{c:g}", "recency_logistic", {"C": c}, recency_logistic_pipeline(c, plan["random_seed"])
    for c in plan["full_logistic_c"]:
        yield f"full_logistic_c{c:g}", "full_logistic", {"C": c}, full_logistic_pipeline(plan["predictor_allowlist"], c, plan["random_seed"])
    for index, settings in enumerate(plan["hist_gradient_boosting"], 1):
        yield f"hist_gradient_boosting_{index}", "hist_gradient_boosting", settings, Pipeline([
            ("model", HistGradientBoostingClassifier(
                **settings, early_stopping=False, random_state=plan["random_seed"])),
        ])


def repeat_probability(model, features):
    classes = np.asarray(model.classes_)
    if sorted(classes.tolist()) != [0, 1]:
        raise RuntimeError(f"Unexpected probability class mapping: {classes}")
    p = model.predict_proba(features)[:, int(np.flatnonzero(classes == 1)[0])]
    if np.any(~np.isfinite(p) | (p < 0) | (p > 1)):
        raise RuntimeError("Invalid repeat-purchase probability")
    return p


def score_method(method, model, data, training_rate):
    if method == "constant_probability":
        p = np.full(len(data["y"]), training_rate)
        return 1 - p, p
    if method == "recency_rule":
        return data["X"][:, 0], None
    features = data["X"][:, :1] if method == "recency_logistic" else data["X"]
    p = repeat_probability(model, features)
    return 1 - p, p


def summarise_months(data, scores, probabilities):
    by_month = []
    for month in sorted(set(data["months"])):
        mask = data["months"] == month
        result = month_metrics(data["y"][mask], scores[mask], data["ids"][mask],
                               None if probabilities is None else probabilities[mask])
        by_month.append({"month": month, **result})
    return by_month


def summary(data, scores, probabilities, months):
    result = {"equal_month_" + key: float(np.mean([row[key] for row in months]))
              for key in ("top_10pct_precision", "top_10pct_recall", "top_20pct_precision",
                          "top_20pct_recall", "top_100_precision", "top_100_recall",
                          "top_500_precision", "top_500_recall", "average_precision_repeat",
                          "average_precision_inactivity", "tied_row_share")}
    for key in ("top_10pct", "top_20pct", "top_100", "top_500"):
        found = sum(row[key + "_found_inactive"] for row in months)
        reviewed = sum(row[key + "_reviewed"] for row in months)
        total_inactive = sum(row["rows"] * row["inactivity_rate"] for row in months)
        result["pooled_" + key + "_precision"] = found / reviewed
        result["pooled_" + key + "_recall"] = found / total_inactive
    all_metrics = month_metrics(data["y"], scores, data["ids"], probabilities)
    for key in ("average_precision_repeat", "average_precision_inactivity",
                "brier_repeat", "log_loss_repeat", "tied_row_share", "largest_tie"):
        result["pooled_" + key] = all_metrics[key]
    return result


def choose_candidate(comparisons, plan):
    candidates = [row for row in comparisons if row["family"] != "constant_probability"]
    best_value = max(row["equal_month_top_10pct_precision"] for row in candidates)
    eligible = [row for row in candidates if best_value - row["equal_month_top_10pct_precision"]
                <= plan["near_tie_precision_tolerance"] + 1e-12]
    family_order = {family: index for index, family in enumerate(plan["method_simplicity_order"])}
    selected = min(eligible, key=lambda row: (family_order[row["family"]], row["candidate_order"]))
    return selected, best_value


def best_in_family(comparisons, family):
    return min((row for row in comparisons if row["family"] == family),
               key=lambda row: (-row["equal_month_top_10pct_precision"], row["candidate_order"]))


def paired_bootstrap(validation, score_by_id, chosen_id, recency_logistic_id, plan):
    customer_rows = defaultdict(list)
    for index, customer_id in enumerate(validation["ids"]):
        customer_rows[customer_id].append(index)
    customers = np.array(sorted(customer_rows))
    rng = np.random.default_rng(plan["random_seed"])
    compared = {"recency_rule": [], recency_logistic_id: []}
    method_ids = sorted({chosen_id, "recency_rule", recency_logistic_id})
    for _ in range(plan["customer_cluster_bootstrap_replicates"]):
        drawn = rng.choice(customers, size=len(customers), replace=True)
        indices = np.concatenate([customer_rows[customer] for customer in drawn])
        draw_ids = np.concatenate([np.full(len(customer_rows[customer]), draw_index)
                                   for draw_index, customer in enumerate(drawn)])
        sampled_months = validation["months"][indices]
        sampled_ids = validation["ids"][indices]
        sampled_y = validation["y"][indices]
        primary = {}
        for candidate_id in method_ids:
            sampled_scores = score_by_id[candidate_id][indices]
            precision = []
            for month in sorted(set(validation["months"])):
                mask = sampled_months == month
                review = review_selection(sampled_y[mask], sampled_scores[mask], sampled_ids[mask],
                                          fraction=.1, duplicate_ids=draw_ids[mask])
                precision.append(review["precision"])
            primary[candidate_id] = float(np.mean(precision))
        for baseline in compared:
            compared[baseline].append(primary[chosen_id] - primary[baseline])
    return {baseline: {"difference_mean": float(np.mean(values)),
                       "percentile_2_5": float(np.percentile(values, 2.5)),
                       "percentile_97_5": float(np.percentile(values, 97.5)),
                       "replicates": len(values)} for baseline, values in compared.items()}


def explain_full_logistic(model, predictors):
    gap_name = "typical_purchase_gap_days"
    names = [name for name in predictors if name != gap_name] + [gap_name, "purchase_gap_unavailable"]
    coefficients = model.named_steps["model"].coef_[0]
    if len(names) != len(coefficients):
        raise RuntimeError("Logistic coefficient count differs from documented transformation")
    return sorted([{"feature": name, "standardized_coefficient_for_repeat": float(value)}
                   for name, value in zip(names, coefficients)],
                  key=lambda item: abs(item["standardized_coefficient_for_repeat"]), reverse=True)


def validation_examples(validation, scores, candidate_id):
    examples = []
    for month in sorted(set(validation["months"])):
        month_indices = np.flatnonzero(validation["months"] == month)
        local_ids = validation["ids"][month_indices]
        local_scores = scores[month_indices]
        local_y = validation["y"][month_indices]
        order = np.lexsort((local_ids, -local_scores))
        budget = max(1, math.floor(.1 * len(month_indices)))
        selected = set(order[:budget].tolist())
        categories = {
            "review_found_inactivity": lambda index: index in selected and local_y[index] == 0,
            "reviewed_but_repeated": lambda index: index in selected and local_y[index] == 1,
            "unreviewed_inactivity": lambda index: index not in selected and local_y[index] == 0,
            "unreviewed_repeat": lambda index: index not in selected and local_y[index] == 1,
        }
        for category, predicate in categories.items():
            match = next((index for index in order if predicate(index)), None)
            if match is None:
                continue
            original = month_indices[match]
            examples.append({"method": candidate_id, "month": month, "case": category,
                             "rank": int(np.flatnonzero(order == match)[0]) + 1,
                             "repeat_purchase_60d": int(local_y[match]),
                             "inactivity_score": float(local_scores[match]),
                             "days_since_last_purchase": float(validation["X"][original, 0]),
                             "purchase_invoices_90d": int(validation["X"][original, 3]),
                             "gross_purchase_sales_90d": float(validation["X"][original, 6]),
                             "purchase_gap_unavailable": bool(np.isnan(validation["X"][original, 10]))})
    return examples


def save_calibration(validation, probability_by_id, comparisons, plan):
    families = ["constant_probability", "recency_logistic", "full_logistic", "hist_gradient_boosting"]
    chosen = [best_in_family(comparisons, family) for family in families]
    output = []
    for row in chosen:
        candidate_id = row["candidate_id"]
        for bin_row in calibration_rows(validation["y"], probability_by_id[candidate_id],
                                        plan["calibration_bins"]):
            output.append({"candidate_id": candidate_id, **bin_row})
    save_csv(REPORTS / "phase_e1_calibration.csv", output)

    fig, axes = plt.subplots(2, 2, figsize=(11, 9), sharex=True, sharey=True)
    for ax, row in zip(axes.ravel(), chosen):
        series = [item for item in output if item["candidate_id"] == row["candidate_id"]]
        ax.plot([0, 1], [0, 1], linestyle="--", color="0.55", linewidth=1)
        ax.plot([item["mean_predicted_repeat"] for item in series],
                [item["observed_repeat_rate"] for item in series], marker="o", linewidth=1.5)
        counts = [item["count"] for item in series]
        count_label = f"n={counts[0]}" if len(counts) == 1 else f"n={min(counts)}–{max(counts)} per bin"
        ax.set(title=row["candidate_id"].replace("_", " ") + "\n" + count_label,
               xlim=(0, 1), ylim=(0, 1))
    fig.supxlabel("Mean predicted repeat-purchase probability")
    fig.supylabel("Observed repeat-purchase share")
    fig.suptitle("Validation calibration; bin counts shown in panel titles")
    fig.tight_layout()
    (REPORTS / "figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(REPORTS / "figures/phase_e1_calibration.png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    return [row["candidate_id"] for row in chosen]


def save_review_figure(monthly, comparisons):
    ids = ["recency_rule", best_in_family(comparisons, "recency_logistic")["candidate_id"],
           best_in_family(comparisons, "full_logistic")["candidate_id"],
           best_in_family(comparisons, "hist_gradient_boosting")["candidate_id"]]
    labels = ["Recency rule", "Recency logistic", "Full logistic", "Histogram boosting"]
    months = sorted({row["month"] for row in monthly})
    x = np.arange(len(ids))
    fig, ax = plt.subplots(figsize=(9, 5))
    for offset, month in zip((-.18, .18), months):
        heights = [next(row["top_10pct_precision"] for row in monthly
                        if row["candidate_id"] == candidate_id and row["month"] == month)
                   for candidate_id in ids]
        ax.bar(x + offset, heights, width=.34, label=month[:7])
    ax.set(title="Inactivity precision among the top 10% reviewed in each validation month",
           ylabel="Precision", ylim=(0, 1), xticks=x, xticklabels=labels)
    ax.legend(title="Scoring month")
    fig.tight_layout()
    fig.savefig(REPORTS / "figures/phase_e1_review_precision.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def run():
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    if plan["train_validation_only"] is not True or plan["reserved_split"] != "test":
        raise RuntimeError("Evaluation plan must reserve the historical test")
    manifest, split_config = load_contract(plan)
    datasets, skipped_test = load_train_validation(plan, manifest, split_config)
    training, validation = datasets["train"], datasets["validation"]
    training_rate = float(training["y"].mean())
    LOCAL.mkdir(parents=True, exist_ok=True)
    comparisons = []
    monthly_results = []
    score_by_id = {}
    probability_by_id = {}
    fitted_models = {}
    artifacts = {}
    prediction_rows = []
    for order, (candidate_id, family, settings, model) in enumerate(candidates(plan)):
        print(f"Fitting/evaluating {candidate_id}", flush=True)
        if model is not None:
            fit_x = training["X"][:, :1] if family == "recency_logistic" else training["X"]
            model.fit(fit_x, training["y"])
            artifact = LOCAL / f"{candidate_id}.joblib"
            joblib.dump(model, artifact)
            artifacts[candidate_id] = {"path": artifact.as_posix(), "sha256": sha256(artifact),
                                       "fit_split": "train", "fit_rows": len(training["y"])}
            fitted_models[candidate_id] = model
        train_scores, train_p = score_method(family, model, training, training_rate)
        val_scores, val_p = score_method(family, model, validation, training_rate)
        score_by_id[candidate_id] = val_scores
        if val_p is not None:
            probability_by_id[candidate_id] = val_p
        train_months = summarise_months(training, train_scores, train_p)
        val_months = summarise_months(validation, val_scores, val_p)
        aggregate = summary(validation, val_scores, val_p, val_months)
        comparison = {"candidate_id": candidate_id, "family": family,
                      "candidate_order": order, "settings": json.dumps(settings, sort_keys=True),
                      "train_equal_month_top_10pct_precision": float(np.mean([
                          row["top_10pct_precision"] for row in train_months])), **aggregate}
        comparisons.append(comparison)
        monthly_results.extend([{"candidate_id": candidate_id, "family": family, **row}
                                for row in val_months])
        for index in range(len(validation["y"])):
            prediction_rows.append({"candidate_id": candidate_id,
                                    "customer_id": validation["ids"][index],
                                    "scoring_at": validation["months"][index],
                                    "repeat_purchase_60d": int(validation["y"][index]),
                                    "inactivity_score": float(val_scores[index]),
                                    "repeat_probability": "" if val_p is None else float(val_p[index])})
    save_csv(REPORTS / "phase_e1_comparison.csv", comparisons)
    save_csv(REPORTS / "phase_e1_monthly.csv", monthly_results)
    save_csv(LOCAL / "validation_predictions.csv", prediction_rows)

    selected, best_value = choose_candidate(comparisons, plan)
    recency_logistic = best_in_family(comparisons, "recency_logistic")
    best_full = best_in_family(comparisons, "full_logistic")
    best_boost = best_in_family(comparisons, "hist_gradient_boosting")
    bootstrap = paired_bootstrap(validation, score_by_id, selected["candidate_id"],
                                 recency_logistic["candidate_id"], plan)
    calibration_candidates = save_calibration(validation, probability_by_id, comparisons, plan)
    save_review_figure(monthly_results, comparisons)
    coefficients = explain_full_logistic(fitted_models[best_full["candidate_id"]],
                                         plan["predictor_allowlist"])
    importance = permutation_importance(fitted_models[best_boost["candidate_id"]],
        validation["X"], validation["y"], scoring="average_precision", n_repeats=3,
        random_state=plan["random_seed"], n_jobs=1)
    permutation = sorted([{"feature": name, "average_precision_drop_repeat": float(mean),
                           "repeat_std": float(std)} for name, mean, std in
                          zip(plan["predictor_allowlist"], importance.importances_mean,
                              importance.importances_std)],
                         key=lambda item: item["average_precision_drop_repeat"], reverse=True)
    examples = validation_examples(validation, score_by_id[selected["candidate_id"]],
                                   selected["candidate_id"])
    result = {
        "selected_candidate": selected["candidate_id"], "selected_family": selected["family"],
        "selected_settings": json.loads(selected["settings"]),
        "best_point_estimate_primary": best_value,
        "selected_primary": selected["equal_month_top_10pct_precision"],
        "near_tie_tolerance": plan["near_tie_precision_tolerance"],
        "recency_logistic_reference": recency_logistic["candidate_id"],
        "full_logistic_explanation_candidate": best_full["candidate_id"],
        "boosting_explanation_candidate": best_boost["candidate_id"],
        "paired_customer_cluster_bootstrap": bootstrap,
        "full_logistic_coefficients": coefficients,
        "boosting_validation_permutation_importance": permutation,
        "validation_examples": examples,
        "calibration_candidates": calibration_candidates,
        "test_rows_skipped_before_feature_label_parsing": skipped_test,
    }
    (REPORTS / "phase_e1_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    model_manifest = {
        "plan_sha256": sha256(PLAN_PATH), "phase_d_manifest_sha256": sha256(Path(plan["input_manifest"])),
        "phase_d_export_sha256": manifest["export_sha256"],
        "runner_sha256": sha256(Path("src/run_phase_e1.py")),
        "metrics_sha256": sha256(Path("src/phase_e1_metrics.py")),
        "requirements_lock_sha256": sha256(Path("requirements.lock.txt")),
        "python_version": os.sys.version.split()[0], "sklearn_version": sklearn.__version__,
        "numpy_version": np.__version__, "joblib_version": joblib.__version__,
        "predictor_allowlist": plan["predictor_allowlist"],
        "fit_split": "train", "fit_rows": len(training["y"]),
        "validation_rows": len(validation["y"]), "test_rows_parsed": 0,
        "artifacts": artifacts,
        "validation_predictions_path": (LOCAL / "validation_predictions.csv").as_posix(),
        "validation_predictions_sha256": sha256(LOCAL / "validation_predictions.csv"),
        "comparison_sha256": sha256(REPORTS / "phase_e1_comparison.csv"),
        "monthly_sha256": sha256(REPORTS / "phase_e1_monthly.csv"),
    }
    (REPORTS / "phase_e1_model_manifest.json").write_text(json.dumps(model_manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Selected {selected['candidate_id']} at equal-month precision {selected['equal_month_top_10pct_precision']:.4f}")
    print("Historical test features and labels were not parsed for model selection")


if __name__ == "__main__":
    run()
