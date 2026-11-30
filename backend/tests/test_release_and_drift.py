import shutil

import numpy as np
import pandas as pd
import pytest

from ml.evaluation.metrics import risk_category
from ml.features.engineering import engineer
from ml.monitoring.psi import distribution, psi, reference_profile
from ml.training.release import load_bundle, release_dir


@pytest.mark.parametrize(
    ("probability", "risk"),
    [(0, "low"), (0.1, "moderate"), (0.2, "high"), (0.6, "very_high"), (1, "very_high")],
)
def test_risk_cutoffs_are_inclusive(probability, risk):
    assert risk_category(probability, [0.1, 0.2, 0.6])[0] == risk


def test_psi_stable_shift_and_missing_bucket():
    values = pd.Series([0, 1, 2, 3] * 50, dtype=float)
    reference = reference_profile(values.to_frame("balance"))["balance"]
    bins = reference["cuts"]
    assert psi(reference["counts"], distribution(values, bins).tolist()) == 0
    assert psi(reference["counts"], distribution(values + 30, bins).tolist()) > 0.25
    assert distribution(pd.Series([np.nan] * 20), bins)[-1] == 20
    with pytest.raises(ValueError):
        psi(reference["counts"], [0])


def test_trained_bundle_matches_inference_features(active_release):
    root, metadata = active_release
    bundle = load_bundle(root, metadata)
    frame = pd.DataFrame([metadata["sample"]])
    actual, expected = (
        bundle["model"].predict_proba(frame),
        bundle["model"].predict_features(engineer(frame)),
    )
    np.testing.assert_allclose(actual, expected, atol=1e-12, rtol=0)
    assert actual.sum() == pytest.approx(1)
    assert metadata["dataset"]["rows_clean"] == 30000


def test_hash_blocks_corrupted_model(active_release, tmp_path):
    root, metadata = active_release
    version = metadata["version"]
    dest = release_dir(tmp_path, version)
    shutil.copytree(release_dir(root, version), dest)
    with (dest / "model.joblib").open("ab") as file:
        file.write(b"unexpected")
    with pytest.raises(ValueError, match="SHA-256"):
        load_bundle(tmp_path, metadata)
    with pytest.raises(ValueError, match="identifier"):
        release_dir(root, "../untrusted")


def test_preprocessing_medians_are_fitted_on_training_partition(active_release, prepared_rows):
    root, metadata = active_release
    model = load_bundle(root, metadata)["model"]
    fitted = model.base.named_steps["preprocess"].named_transformers_["financial"]
    training = engineer(prepared_rows.loc[prepared_rows["split"].eq("train")])
    np.testing.assert_allclose(fitted.named_steps["impute"].statistics_, training.median())
    assert not np.allclose(training.median(), engineer(prepared_rows).median())


def test_promotion_rejects_validation_failure_before_deploying(active_release, tmp_path):
    import copy

    from ml.pipelines.io import write_json
    from ml.training.release import promote

    _, original = active_release
    candidate = copy.deepcopy(original)
    next(row for row in candidate["comparison"] if row["selected"])["validation"]["roc_auc"] = 0.5
    write_json(release_dir(tmp_path, candidate["version"]) / "evaluation.json", candidate)
    with pytest.raises(ValueError, match="validation promotion gates"):
        promote(tmp_path, candidate["version"])
    assert not (tmp_path / "active.json").exists()
