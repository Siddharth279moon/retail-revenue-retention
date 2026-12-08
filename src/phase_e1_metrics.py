"""Validation-only ranking and probability measures for Phase E1."""

import math

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss


def review_budget(population, fraction=None, fixed_count=None):
    if (fraction is None) == (fixed_count is None):
        raise ValueError("Supply exactly one of fraction or fixed_count")
    if fixed_count is not None:
        return fixed_count if population >= fixed_count else None
    return max(1, math.floor(fraction * population))


def review_selection(repeat_labels, inactivity_scores, customer_ids, *, fraction=None,
                     fixed_count=None, duplicate_ids=None):
    """Rank within one month; ID breaks score ties, then bootstrap draw ID."""
    labels = np.asarray(repeat_labels, dtype=int)
    scores = np.asarray(inactivity_scores, dtype=float)
    ids = np.asarray(customer_ids, dtype=str)
    if len(labels) != len(scores) or len(labels) != len(ids):
        raise ValueError("Review arrays have different lengths")
    if not len(labels) or np.any(~np.isfinite(scores)):
        raise ValueError("Review scores must be finite and nonempty")
    budget = review_budget(len(labels), fraction, fixed_count)
    if budget is None:
        return None
    duplicate_keys = np.zeros(len(labels), dtype=int) if duplicate_ids is None else np.asarray(duplicate_ids)
    order = np.lexsort((duplicate_keys, ids, -scores))
    chosen = order[:budget]
    inactive = labels == 0
    true_positives = int(inactive[chosen].sum())
    return {
        "eligible": len(labels), "reviewed": budget, "inactivity_cases": int(inactive.sum()),
        "found_inactive": true_positives, "precision": true_positives / budget,
        "recall": true_positives / inactive.sum() if inactive.any() else None,
        "selected_indices": chosen,
    }


def tie_summary(scores):
    _, counts = np.unique(np.asarray(scores), return_counts=True)
    return {"tied_row_share": int(counts[counts > 1].sum()) / int(counts.sum()),
            "largest_tie": int(counts.max()), "unique_scores": len(counts)}


def month_metrics(labels, inactivity_scores, customer_ids, repeat_probabilities=None):
    labels = np.asarray(labels, dtype=int)
    scores = np.asarray(inactivity_scores, dtype=float)
    result = {
        "rows": len(labels), "repeat_rate": float(labels.mean()),
        "inactivity_rate": float((1 - labels).mean()),
        "average_precision_repeat": float(average_precision_score(labels, -scores)),
        "average_precision_inactivity": float(average_precision_score(1 - labels, scores)),
        **tie_summary(scores),
    }
    for label, fraction, count in (("top_10pct", .1, None), ("top_20pct", .2, None),
                                   ("top_100", None, 100), ("top_500", None, 500)):
        review = review_selection(labels, scores, customer_ids, fraction=fraction, fixed_count=count)
        result[label + "_reviewed"] = None if review is None else review["reviewed"]
        result[label + "_precision"] = None if review is None else review["precision"]
        result[label + "_recall"] = None if review is None else review["recall"]
        result[label + "_found_inactive"] = None if review is None else review["found_inactive"]
    if repeat_probabilities is not None:
        probabilities = np.asarray(repeat_probabilities, dtype=float)
        if np.any((probabilities < 0) | (probabilities > 1) | ~np.isfinite(probabilities)):
            raise ValueError("Repeat probabilities outside [0, 1]")
        if not np.allclose(scores, 1 - probabilities, rtol=0, atol=1e-12):
            raise ValueError("Inactivity score must equal one minus repeat probability")
        result["brier_repeat"] = float(brier_score_loss(labels, probabilities))
        result["log_loss_repeat"] = float(log_loss(labels, probabilities, labels=[0, 1]))
    else:
        result["brier_repeat"] = None
        result["log_loss_repeat"] = None
    return result


def calibration_rows(labels, probabilities, bins=10):
    """Equal-count score bins; constant predictions make one bin."""
    labels = np.asarray(labels, dtype=int)
    probabilities = np.asarray(probabilities, dtype=float)
    if np.unique(probabilities).size == 1:
        groups = [np.arange(len(labels))]
    else:
        groups = np.array_split(np.argsort(probabilities, kind="stable"), min(bins, len(labels)))
    return [{"bin": index + 1, "count": len(indices),
             "mean_predicted_repeat": float(probabilities[indices].mean()),
             "observed_repeat_rate": float(labels[indices].mean())}
            for index, indices in enumerate(groups) if len(indices)]
