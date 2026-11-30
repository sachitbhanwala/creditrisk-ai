import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from ml.features.definitions import FEATURE_COLUMNS, INPUT_COLUMNS
from ml.features.engineering import engineer


class BalancedXGB(XGBClassifier):
    """Estimate class weighting inside each fold, using only its fitting outcomes."""

    def fit(self, X, y, **kwargs):
        counts = np.bincount(y, minlength=2)
        weights = np.where(np.asarray(y) == 1, counts[0] / max(counts[1], 1), 1.0)
        return super().fit(X, y, sample_weight=weights, **kwargs)


class CalibratedRiskModel(ClassifierMixin, BaseEstimator):
    """Apply the training-fold sigmoid to the final classifier's scores."""

    def __init__(self, base, sigmoid):
        self.base = base
        self.sigmoid = sigmoid
        self.classes_ = np.array([0, 1])
        self.feature_names_in_ = np.array(INPUT_COLUMNS)

    def predict_features(self, features: pd.DataFrame) -> np.ndarray:
        return self.sigmoid.predict_proba(log_odds(self.base.predict_proba(features)[:, 1]))

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.predict_features(engineer(X))

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.classes_[(self.predict_proba(X)[:, 1] >= 0.5).astype(int)]


def log_odds(probability: np.ndarray) -> np.ndarray:
    probability = np.clip(probability, 1e-6, 1 - 1e-6)
    return np.log(probability / (1 - probability)).reshape(-1, 1)


def candidates(seed: int) -> dict:
    models = {
        "dummy": (DummyClassifier(strategy="prior"), {}, False),
        "logistic_regression": (
            LogisticRegression(class_weight="balanced", max_iter=1500, random_state=seed),
            {"model__C": [0.1, 1.0, 10.0]},
            True,
        ),
        "random_forest": (
            RandomForestClassifier(
                n_estimators=140, class_weight="balanced_subsample", random_state=seed, n_jobs=2
            ),
            {"model__max_depth": [8, 15], "model__min_samples_leaf": [12, 35]},
            False,
        ),
        "xgboost": (
            BalancedXGB(
                n_estimators=220,
                learning_rate=0.05,
                random_state=seed,
                n_jobs=2,
                tree_method="hist",
                eval_metric="logloss",
            ),
            {"model__max_depth": [2, 4], "model__min_child_weight": [5, 20]},
            False,
        ),
    }
    result = {}
    for name, (model, parameters, scale) in models.items():
        preprocess = ColumnTransformer(
            [
                (
                    "financial",
                    Pipeline(
                        [
                            ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                            ("scale", StandardScaler() if scale else "passthrough"),
                        ]
                    ),
                    FEATURE_COLUMNS,
                ),
            ]
        )
        result[name] = (Pipeline([("preprocess", preprocess), ("model", model)]), parameters)
    return result
