import json
import os
import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold, cross_val_predict

from ml.data_ingestion.uci import ARCHIVE_NAME, sha256, subgroup_values
from ml.evaluation.metrics import measure, risk_category, validation_boundaries
from ml.evaluation.plots import render
from ml.explainability.shap_values import RiskExplainer
from ml.features.definitions import INPUT_COLUMNS, TARGET, feature_dictionary
from ml.features.engineering import engineer
from ml.monitoring.psi import reference_profile
from ml.pipelines.io import write_json
from ml.preprocessing.split import groups_for
from ml.training.estimators import CalibratedRiskModel, candidates, log_odds

REGISTRY_NAME = "creditrisk-default"


def train(data_dir: Path, root: Path, config: dict) -> dict:
    profile = json.loads((data_dir / "processed/profile.json").read_text())
    if (
        sha256(data_dir / "raw" / ARCHIVE_NAME) != profile["dataset_sha256"]
        or profile["split_seed"] != config["seed"]
    ):
        raise ValueError("Run prepare with the current archive and training configuration")
    customers = pd.read_parquet(data_dir / "processed/customers.parquet")
    splits = {
        name: customers.loc[customers["split"].eq(name)].reset_index(drop=True)
        for name in ("train", "validation", "test")
    }
    train_rows, validation, test_rows = (splits[key] for key in ("train", "validation", "test"))
    x_train, y_train = engineer(train_rows), train_rows[TARGET]
    x_valid, y_valid = engineer(validation), validation[TARGET]
    groups = groups_for(train_rows)
    seed = config["seed"]
    cv = list(
        StratifiedGroupKFold(n_splits=config["cv_folds"], shuffle=True, random_state=seed).split(
            x_train, y_train, groups
        )
    )
    comparison, fitted = [], {}
    version = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]

    for name, (estimator, parameters) in candidates(seed).items():
        started = perf_counter()
        search = GridSearchCV(
            estimator,
            parameters,
            scoring="average_precision",
            cv=cv,
            n_jobs=1,
            error_score="raise",
            refit=True,
        ).fit(x_train, y_train)
        out_of_fold = cross_val_predict(
            clone(search.best_estimator_),
            x_train,
            y_train,
            cv=cv,
            method="predict_proba",
        )[:, 1]
        sigmoid = LogisticRegression(C=1e4).fit(log_odds(out_of_fold), y_train)
        model = CalibratedRiskModel(search.best_estimator_, sigmoid)
        probabilities = model.predict_features(x_valid)[:, 1]
        boundaries = validation_boundaries(y_valid, probabilities, config)
        metrics = measure(y_valid, probabilities, boundaries[1], curves=True)
        row = {
            "name": name,
            "parameters": search.best_params_,
            "cv_average_precision": search.best_score_,
            "training_seconds": perf_counter() - started,
            "boundaries": boundaries,
            "validation": metrics,
            "selected": False,
        }
        comparison.append(row)
        fitted[name] = model
        print(
            f"{name}: validation AP={metrics['average_precision']:.4f}, "
            f"Brier={metrics['brier']:.4f}",
            flush=True,
        )

    chosen = max(
        comparison,
        key=lambda row: (
            row["validation"]["average_precision"] - row["validation"]["brier"],
            row["validation"]["roc_auc"],
        ),
    )
    chosen["selected"] = True
    name = chosen["name"]
    model = fitted[name]
    boundaries = chosen["boundaries"]
    test_features = engineer(test_rows)
    probabilities = model.predict_features(test_features)[:, 1]
    test = measure(test_rows[TARGET], probabilities, boundaries[1], curves=True)
    test.update(error_analysis(test_rows, probabilities, boundaries))

    background = x_train.sample(
        n=min(len(x_train), config["shap_background_size"]), random_state=seed
    )
    explained = test_features.sample(
        n=min(len(test_features), config["shap_evaluation_size"]), random_state=seed
    )
    explanation = RiskExplainer(model, background, seed, config["shap_permutations"]).explain(
        explained
    )
    dictionary = feature_dictionary()
    importance = sorted(
        [
            {"feature": f["name"], "label": f["label"], "value": float(value)}
            for f, value in zip(dictionary, np.abs(explanation.values).mean(axis=0))
        ],
        key=lambda row: -row["value"],
    )

    root = root.resolve()
    releases = root / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=releases) as temp:
        directory = Path(temp)
        render(directory, comparison, test, importance, explanation, explained)
        joblib.dump(
            {"model": model, "background": background}, directory / "model.joblib", compress=3
        )
        tracking_uri, registry = log_runs(
            root,
            directory,
            version,
            comparison,
            fitted,
            config,
            profile,
            test,
            dictionary,
            train_rows,
        )
        sample = train_rows.loc[train_rows[TARGET].eq(1), INPUT_COLUMNS].iloc[0].to_dict()
        metadata = {
            "version": version,
            "name": name,
            "created_at": datetime.now(UTC).isoformat(),
            "bundle_sha256": sha256(directory / "model.joblib"),
            "dataset": profile,
            "config": config,
            "features": dictionary,
            "comparison": comparison,
            "test": test,
            "global_importance": importance,
            "reference": reference_profile(x_train),
            "boundaries": boundaries,
            "sample": sample,
            "tracking_uri": tracking_uri,
            "registry": registry,
        }
        write_json(directory / "evaluation.json", metadata)
        shutil.move(str(directory), releases / version)
    return {
        "version": version,
        "model": name,
        "test": {
            key: test[key] for key in ("roc_auc", "pr_auc", "average_precision", "brier", "ks")
        },
        "registry": registry,
        "promoted": False,
    }


def error_analysis(rows: pd.DataFrame, probabilities: np.ndarray, boundaries: list[float]) -> dict:
    y = rows[TARGET].to_numpy()
    predicted = probabilities >= boundaries[1]
    groups = subgroup_values(rows)
    segments = []
    for field in groups:
        for group in groups[field].dropna().unique():
            mask = groups[field].eq(group).to_numpy()
            if mask.sum() < 30:
                segments.append(
                    {
                        "attribute": field,
                        "group": str(group),
                        "count": int(mask.sum()),
                        "suppressed": True,
                    }
                )
            else:
                segments.append(
                    {
                        "attribute": field,
                        "group": str(group),
                        "suppressed": False,
                        **measure(y[mask], probabilities[mask], boundaries[1]),
                    }
                )
    patterns = []
    for label, mask in [
        ("false_negative", ~predicted & (y == 1)),
        ("false_positive", predicted & (y == 0)),
    ]:
        patterns.append(
            {
                "type": label,
                "count": int(mask.sum()),
                "mean_probability": float(probabilities[mask].mean()) if mask.any() else None,
                "mean_latest_status": float(rows.loc[mask, "status_1"].mean())
                if mask.any()
                else None,
            }
        )
    bands = []
    categories = np.array([risk_category(p, boundaries)[0] for p in probabilities])
    for label in ("low", "moderate", "high", "very_high"):
        mask = categories == label
        bands.append(
            {
                "risk": label,
                "count": int(mask.sum()),
                "observed_default_rate": float(y[mask].mean()) if mask.any() else None,
                "mean_probability": float(probabilities[mask].mean()) if mask.any() else None,
            }
        )
    return {"segments": segments, "errors": patterns, "risk_bands": bands}


def log_runs(
    root, directory, version, comparison, fitted, config, profile, test, dictionary, train_rows
):
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI") or f"sqlite:///{root / 'mlflow.db'}"
    mlflow.set_tracking_uri(tracking_uri)
    client = mlflow.MlflowClient()
    experiment = client.get_experiment_by_name("CreditRisk AI")
    if experiment is None:
        client.create_experiment(
            "CreditRisk AI",
            artifact_location=(
                (root / "mlflow-artifacts").as_uri() if tracking_uri.startswith("sqlite:") else None
            ),
        )
    mlflow.set_experiment("CreditRisk AI")
    for row in comparison:
        name = row["name"]
        with mlflow.start_run(run_name=f"{version}/{name}") as run:
            mlflow.set_tags(
                {
                    "release": version,
                    "dataset_sha256": profile["dataset_sha256"],
                    "selection_status": "selected" if row["selected"] else "comparison",
                }
            )
            mlflow.log_params(
                {
                    "model": name,
                    "seed": config["seed"],
                    "cv_folds": config["cv_folds"],
                    "calibration": "out_of_fold_sigmoid",
                    **{
                        key: value
                        for key, value in fitted[name]
                        .base.named_steps["model"]
                        .get_params()
                        .items()
                        if value is not None
                    },
                }
            )
            mlflow.log_metrics(
                {
                    "cv_average_precision": row["cv_average_precision"],
                    "training_seconds": row["training_seconds"],
                }
            )
            for subset, metrics in [
                ("validation", row["validation"]),
                *(([("test", test)]) if row["selected"] else []),
            ]:
                mlflow.log_metrics(
                    {
                        f"{subset}_{key}": value
                        for key, value in metrics.items()
                        if isinstance(value, (int, float))
                    }
                )
            mlflow.log_dict(
                {"features": dictionary, "input_columns": INPUT_COLUMNS}, "features.json"
            )
            mlflow.log_dict(profile, "dataset_profile.json")
            mlflow.log_dict(row["validation"], "validation.json")
            mlflow.log_dict(config, "training_config.json")
            mlflow.log_artifact(str(directory / "comparison.png"), artifact_path="plots")
            if row["selected"]:
                mlflow.log_dict(test, "test.json")
                for plot in directory.glob("*.png"):
                    if plot.name != "comparison.png":
                        mlflow.log_artifact(str(plot), artifact_path="plots")
                mlflow.log_artifact(str(directory / "model.joblib"), artifact_path="serving")
            example = train_rows.loc[:2, INPUT_COLUMNS].astype(float)
            logged = mlflow.sklearn.log_model(
                fitted[name],
                name="classifier",
                code_paths=["ml"],
                signature=mlflow.models.infer_signature(
                    example, fitted[name].predict_proba(example)
                ),
                pyfunc_predict_fn="predict_proba",
                pip_requirements=[
                    "mlflow==3.5.1",
                    "numpy==2.2.6",
                    "pandas==2.2.3",
                    "scikit-learn==1.6.1",
                    "xgboost==2.1.4",
                ],
            )
            if row["selected"]:
                registered = mlflow.register_model(logged.model_uri, REGISTRY_NAME)
                registry = {
                    "name": REGISTRY_NAME,
                    "version": str(registered.version),
                    "run_id": run.info.run_id,
                    "model_uri": logged.model_uri,
                }
    return tracking_uri, registry
