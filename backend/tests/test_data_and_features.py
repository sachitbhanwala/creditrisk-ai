import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.data_ingestion.uci import ARCHIVE_NAME, load_archive, sha256
from ml.features.definitions import (
    BILLS,
    FEATURE_COLUMNS,
    INPUT_COLUMNS,
    PAYMENTS,
    STATUSES,
    TARGET,
)
from ml.features.engineering import engineer
from ml.preprocessing.split import groups_for
from ml.validation.profile import validate


def test_real_workbook_schema_and_hash(workbook):
    assert len(workbook) == 30000
    assert list(workbook[INPUT_COLUMNS].columns) == INPUT_COLUMNS
    assert int(workbook[TARGET].sum()) == 6636
    archive = Path("data/raw") / ARCHIVE_NAME
    profile = json.loads(Path("data/processed/profile.json").read_text())
    assert len(sha256(archive)) == 64
    assert sha256(archive) == profile["dataset_sha256"]


def test_archive_rejects_invalid_input(tmp_path):
    import zipfile

    broken = tmp_path / "archive.zip"
    with zipfile.ZipFile(broken, "w") as archive:
        archive.writestr("unexpected.txt", "unexpected member")
    with pytest.raises(KeyError):
        load_archive(broken)


def test_validates_schema_and_flags_missing_invalid_and_duplicate(workbook):
    with pytest.raises(ValueError, match="schema"):
        validate(workbook.drop(columns=TARGET))
    rows = workbook.head(300).astype(float)
    rows.loc[0, "credit_limit"] = 0
    rows.loc[1, "bill_2"] = np.nan
    rows.loc[2, "source_id"] = rows.loc[3, "source_id"]
    clean, profile = validate(rows)
    assert len(clean) == 296
    assert profile["missing_counts"]["bill_2"] == 1
    assert profile["invalid_counts"]["credit_limit"] == 1
    assert profile["duplicate_id_rows"] == 2


def test_real_features_and_safe_handling(public_sample):
    raw = pd.DataFrame([public_sample])
    calculated = engineer(raw).iloc[0]
    assert list(calculated.index) == FEATURE_COLUMNS
    bill = public_sample["bill_1"]
    assert calculated["credit_utilization"] == max(bill, 0) / public_sample["credit_limit"]
    assert calculated["outstanding_balance"] == max(bill - public_sample["payment_1"], 0)
    assert calculated["average_bill"] == np.mean([public_sample[key] for key in BILLS])
    assert calculated["delayed_months"] == sum(public_sample[key] > 0 for key in STATUSES)
    altered = raw.assign(credit_limit=0)
    altered[BILLS] = 0
    altered[PAYMENTS] = -1
    altered[STATUSES] = np.nan
    invalid = engineer(altered).iloc[0]
    for field in ("credit_utilization", "payment_to_bill", "average_payment", "delayed_months"):
        assert np.isnan(invalid[field])
    assert not np.isinf(invalid).any()


def test_split_is_unleaked_and_approximately_stratified(prepared_rows):
    size, rate = len(prepared_rows), prepared_rows[TARGET].mean()
    sets = []
    for name, proportion in [("train", 0.70), ("validation", 0.15), ("test", 0.15)]:
        part = prepared_rows[prepared_rows["split"].eq(name)]
        assert abs(len(part) / size - proportion) < 0.01
        assert abs(part[TARGET].mean() - rate) < 0.01
        sets.append(set(groups_for(part)))
    for i, group in enumerate(sets):
        assert all(not (group & other) for other in sets[i + 1 :])
