import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

import joblib

from ml.data_ingestion.uci import sha256
from ml.pipelines.io import write_json


def release_dir(root: Path, version: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{1,100}", version):
        raise ValueError("Invalid model version identifier")
    return root / "releases" / version


def read_release(root: Path, version: str) -> dict:
    metadata = json.loads((release_dir(root, version) / "evaluation.json").read_text())
    if metadata.get("version") != version:
        raise ValueError("Release metadata version mismatch")
    return metadata


def load_bundle(root: Path, metadata: dict) -> dict:
    binary = release_dir(root, metadata["version"]) / "model.joblib"
    if sha256(binary) != metadata["bundle_sha256"]:
        raise ValueError("Release artifact SHA-256 mismatch")
    return joblib.load(binary)


def promote(root: Path, version: str) -> dict:
    """Explicit operator action. The runtime only reads the atomic local manifest."""
    candidate = read_release(root, version)
    selected = next(item for item in candidate["comparison"] if item["selected"])
    baseline = next(item for item in candidate["comparison"] if item["name"] == "dummy")
    validation = selected["validation"]
    policy = candidate["config"]["promotion"]
    if (
        validation["roc_auc"] < policy["minimum_roc_auc"]
        or validation["brier"] > policy["maximum_brier"]
        or validation["average_precision"] <= baseline["validation"]["average_precision"]
        or validation["brier"] >= baseline["validation"]["brier"]
    ):
        raise ValueError("Candidate failed validation promotion gates")
    bundle = load_bundle(root, candidate)
    import pandas as pd

    probabilities = bundle["model"].predict_proba(pd.DataFrame([candidate["sample"]]))[0]
    if not (0 < probabilities[1] < 1 and abs(float(probabilities.sum()) - 1) < 1e-8):
        raise ValueError("Candidate failed inference smoke test")
    from mlflow import MlflowClient

    client = MlflowClient(
        tracking_uri=os.getenv("MLFLOW_TRACKING_URI") or candidate["tracking_uri"]
    )
    registry = candidate["registry"]
    registered = client.get_model_version(registry["name"], registry["version"])
    if registered.run_id != registry["run_id"]:
        raise ValueError("Registry run does not match evaluated release")
    client.set_registered_model_alias(registry["name"], "reviewed", registry["version"])
    marker = {"version": version, "promoted_at": datetime.now(UTC).isoformat()}
    history = root / "promotions"
    write_json(history / (marker["promoted_at"].replace(":", "-") + ".json"), marker)
    write_json(root / "active.json", marker)
    return marker
