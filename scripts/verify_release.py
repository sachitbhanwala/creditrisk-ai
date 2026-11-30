"""Verify a promoted release against its tracked MLflow alias and public sample."""

import json
import os
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from ml.training.release import load_bundle, read_release


def main() -> None:
    root = Path("artifacts")
    version = json.loads((root / "active.json").read_text())["version"]
    metadata = read_release(root, version)
    registry = metadata["registry"]
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI") or metadata["tracking_uri"])
    client = mlflow.MlflowClient()
    alias = client.get_model_version_by_alias(registry["name"], "reviewed")
    assert str(alias.version) == registry["version"] and alias.run_id == registry["run_id"]
    reports = client.search_runs(
        [client.get_run(alias.run_id).info.experiment_id],
        f"tags.release = '{version}'",
    )
    assert len(reports) == 4
    tracked = mlflow.pyfunc.load_model(f"models:/{registry['name']}@reviewed")
    serving = load_bundle(root, metadata)["model"]
    sample = pd.DataFrame([metadata["sample"]]).astype(float)
    missing = sample.assign(bill_1=np.nan)
    np.testing.assert_allclose(tracked.predict(sample), serving.predict_proba(sample))
    np.testing.assert_allclose(tracked.predict(missing), serving.predict_proba(missing))
    print(f"{version} verified against MLflow registry version {registry['version']}")


if __name__ == "__main__":
    main()
