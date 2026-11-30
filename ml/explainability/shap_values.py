import numpy as np
import pandas as pd
import shap

from ml.features.definitions import FEATURE_COLUMNS, FEATURES


class RiskExplainer:
    """Permutation SHAP on the calibrated default probability."""

    def __init__(self, model, background: pd.DataFrame, seed: int, permutations: int):
        # sklearn imputes missing medians, but SHAP's standard tabular mask uses numerical
        # equality; use a finite sentinel in its coordinate space and decode it before scoring.
        self.missing = -1e20
        masker = shap.maskers.Independent(background.fillna(self.missing).to_numpy())
        self.explainer = shap.PermutationExplainer(
            lambda values: model.predict_features(
                pd.DataFrame(values, columns=FEATURE_COLUMNS).replace(self.missing, np.nan)
            )[:, 1],
            masker,
            seed=seed,
            feature_names=FEATURE_COLUMNS,
        )
        self.max_evals = permutations * (2 * len(FEATURE_COLUMNS) + 1)

    def explain(self, features: pd.DataFrame):
        return self.explainer(
            features.fillna(self.missing).to_numpy(),
            max_evals=self.max_evals,
            silent=True,
        )


def contributions(features: pd.Series, shap_values: np.ndarray) -> list[dict]:
    ranked = sorted(zip(FEATURE_COLUMNS, shap_values), key=lambda item: -abs(item[1]))
    return [
        {
            "feature": key,
            "label": FEATURES[key][0],
            "value": None if pd.isna(features[key]) else float(features[key]),
            "contribution": float(value),
        }
        for key, value in ranked
    ]
