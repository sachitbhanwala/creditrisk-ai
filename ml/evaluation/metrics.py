import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    auc,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

RISK = [
    ("low", "Standard review"),
    ("moderate", "Additional documentation required"),
    ("high", "Manual risk assessment"),
    ("very_high", "Priority human review"),
]


def risk_category(probability: float, boundaries: list[float]) -> tuple[str, str]:
    return RISK[int(np.searchsorted(boundaries, probability, side="right"))]


def validation_boundaries(y, probabilities: np.ndarray, config: dict) -> list[float]:
    false_positive, true_positive, values = roc_curve(y, probabilities, drop_intermediate=False)
    negatives, positives = int((y == 0).sum()), int((y == 1).sum())
    costs = (
        false_positive * negatives * config["false_positive_cost"]
        + (1 - true_positive) * positives * config["false_negative_cost"]
    )
    # Include an all-negative decision when it minimizes the configured validation cost.
    center = min(float(values[costs.argmin()]), 1 - 2e-6)
    center = max(center, 2e-6)
    rule = config["risk_rule"]
    lower = np.quantile(probabilities[y == 0], rule["lower_negative_quantile"])
    upper = np.quantile(probabilities[y == 1], rule["upper_positive_quantile"])
    return [float(min(lower, center - 1e-6)), center, float(max(upper, center + 1e-6))]


def measure(y, probabilities: np.ndarray, cutoff: float, curves: bool = False) -> dict:
    predicted = probabilities >= cutoff
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    both_classes = len(np.unique(y)) == 2
    precision, recall, _ = (
        precision_recall_curve(y, probabilities) if both_classes else ([], [], [])
    )
    fpr, tpr, _ = roc_curve(y, probabilities) if both_classes else ([], [], [])
    fraction, mean = calibration_curve(y, probabilities, n_bins=10, strategy="quantile")
    result = {
        "count": int(len(y)),
        "defaults": int(np.sum(y)),
        "accuracy": float(accuracy_score(y, predicted)),
        "precision": float(precision_score(y, predicted, zero_division=0)),
        "recall": float(recall_score(y, predicted, zero_division=0)),
        "f1": float(f1_score(y, predicted, zero_division=0)),
        "roc_auc": float(roc_auc_score(y, probabilities)) if both_classes else None,
        "pr_auc": float(auc(recall, precision)) if both_classes else None,
        "average_precision": float(average_precision_score(y, probabilities))
        if both_classes
        else None,
        "brier": float(brier_score_loss(y, probabilities)),
        "fpr": float(fp / (fp + tn)) if fp + tn else None,
        "fnr": float(fn / (fn + tp)) if fn + tp else None,
        "ks": float(np.max(tpr - fpr)) if both_classes else None,
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
    }
    if curves:
        result["curves"] = {
            "roc": [{"x": float(x), "y": float(v)} for x, v in zip(fpr, tpr)],
            "precision_recall": [{"x": float(x), "y": float(v)} for x, v in zip(recall, precision)],
            "calibration": [{"x": float(x), "y": float(v)} for x, v in zip(mean, fraction)],
        }
    return result
