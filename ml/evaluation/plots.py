from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import seaborn as sns  # noqa: E402
import shap  # noqa: E402

from ml.features.definitions import FEATURE_COLUMNS, FEATURES  # noqa: E402


def render(directory: Path, comparison: list, test: dict, importance: list, explanation, features):
    sns.set_theme(style="whitegrid", palette="colorblind")
    for name, xlabel, ylabel in [
        ("roc", "False positive rate", "True positive rate"),
        ("precision_recall", "Recall", "Precision"),
        ("calibration", "Mean predicted probability", "Observed default frequency"),
    ]:
        fig, ax = plt.subplots()
        for row in comparison:
            points = row["validation"]["curves"][name]
            ax.plot([p["x"] for p in points], [p["y"] for p in points], label=row["name"])
        points = test["curves"][name]
        ax.plot([p["x"] for p in points], [p["y"] for p in points], "--", label="Selected · test")
        ax.set(xlabel=xlabel, ylabel=ylabel, xlim=(0, 1), ylim=(0, 1.03))
        if name in ("roc", "calibration"):
            ax.plot([0, 1], [0, 1], color="0.7", linewidth=1, linestyle=":")
        ax.legend(fontsize=8)
        _save(fig, directory / f"{name}.png")

    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for ax, title, result in [
        (
            axes[0],
            "Selected · validation",
            next(r["validation"] for r in comparison if r["selected"]),
        ),
        (axes[1], "Selected · held-out test", test),
    ]:
        sns.heatmap(
            result["confusion_matrix"], annot=True, fmt="d", cmap="Blues", cbar=False, ax=ax
        )
        ax.set(title=title, xlabel="Predicted default", ylabel="Observed default")
    _save(fig, directory / "confusion_matrix.png")

    fig, ax = plt.subplots(figsize=(8, 4))
    indexes = np.arange(len(comparison))
    for i, metric in enumerate(["roc_auc", "average_precision", "brier"]):
        ax.bar(
            indexes + (i - 1) * 0.23,
            [row["validation"][metric] for row in comparison],
            width=0.23,
            label=metric,
        )
    ax.set_xticks(indexes, [row["name"] for row in comparison], rotation=10)
    ax.legend()
    _save(fig, directory / "comparison.png")

    fig, ax = plt.subplots(figsize=(8, 6))
    top = importance[:12][::-1]
    ax.barh([row["label"] for row in top], [row["value"] for row in top], color="#2456a6")
    ax.set(xlabel="Mean absolute SHAP contribution (probability)")
    _save(fig, directory / "feature_importance.png")

    shap.summary_plot(
        explanation.values,
        features,
        feature_names=[FEATURES[key][0] for key in FEATURE_COLUMNS],
        show=False,
        max_display=12,
    )
    _save(plt.gcf(), directory / "shap_summary.png")


def _save(figure, path: Path):
    figure.tight_layout()
    figure.savefig(path, dpi=135, bbox_inches="tight")
    plt.close(figure)
