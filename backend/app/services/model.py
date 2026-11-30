import json
from datetime import datetime
from pathlib import Path
from threading import Lock
from time import perf_counter
from uuid import uuid4

import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from backend.app.core.errors import ServiceError
from backend.app.models.database import ModelVersion, Prediction
from backend.app.schemas.predictions import Assessment
from ml.evaluation.metrics import risk_category
from ml.features.definitions import INPUT_COLUMNS
from ml.features.engineering import engineer
from ml.training.release import load_bundle, read_release


class Runtime:
    def __init__(self, root: Path):
        self.metadata = None
        self.promoted_at = None
        self.lock = Lock()
        manifest = root / "active.json"
        if not manifest.exists():
            return
        from ml.explainability.shap_values import RiskExplainer

        deployed = json.loads(manifest.read_text())
        self.metadata = read_release(root, deployed["version"])
        self.promoted_at = datetime.fromisoformat(deployed["promoted_at"])
        bundle = load_bundle(root, self.metadata)
        self.model = bundle["model"]
        config = self.metadata["config"]
        self.explainer = RiskExplainer(
            self.model, bundle["background"], config["seed"], config["shap_permutations"]
        )

    def require_metadata(self) -> dict:
        if self.metadata is None:
            raise ServiceError(503, "model_unavailable", "No reviewed model is active")
        return self.metadata

    def register_active(self, session) -> None:
        if self.metadata is None:
            return
        meta = self.metadata
        values = {
            "version": meta["version"],
            "name": meta["name"],
            "dataset_sha256": meta["dataset"]["dataset_sha256"],
            "registry_version": meta["registry"]["version"],
            "created_at": datetime.fromisoformat(meta["created_at"]),
            "promoted_at": self.promoted_at,
        }
        insert = pg_insert if session.bind.dialect.name == "postgresql" else sqlite_insert
        statement = insert(ModelVersion).values(**values)
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[ModelVersion.version], set_={"promoted_at": values["promoted_at"]}
            )
        )

    def score(self, records: list[Assessment], request_id: str, source: str) -> list[Prediction]:
        from ml.explainability.shap_values import contributions

        meta = self.require_metadata()
        started = perf_counter()
        data = [record.model_dump() for record in records]
        features = engineer(pd.DataFrame(data, columns=INPUT_COLUMNS))
        with self.lock:
            probabilities = self.model.predict_features(features)[:, 1]
            explanations = self.explainer.explain(features)
        elapsed = (perf_counter() - started) * 1000 / len(records)
        result = []
        for i, probability in enumerate(probabilities):
            risk, recommendation = risk_category(probability, meta["boundaries"])
            effects = contributions(features.iloc[i], explanations.values[i])
            baseline = float(explanations.base_values[i])
            summary = f"The calibrated model estimates {probability:.1%} next-month default risk."
            increasing = [item["label"] for item in effects if item["contribution"] > 1e-8][:2]
            decreasing = [item["label"] for item in effects if item["contribution"] < -1e-8][:2]
            if increasing:
                summary += f" Largest upward contributions: {', '.join(increasing)}."
            if decreasing:
                summary += f" Largest downward contributions: {', '.join(decreasing)}."
            result.append(
                Prediction(
                    id=str(uuid4()),
                    request_id=request_id,
                    model_version=meta["version"],
                    probability=float(probability),
                    risk=risk,
                    recommendation=recommendation,
                    latency_ms=elapsed,
                    source=source,
                    missing_fields=[key for key, value in data[i].items() if value is None],
                    engineered={
                        k: None if pd.isna(v) else float(v) for k, v in features.iloc[i].items()
                    },
                    explanation={
                        "baseline": baseline,
                        "contributions": effects,
                        "summary": summary,
                    },
                )
            )
        return result
