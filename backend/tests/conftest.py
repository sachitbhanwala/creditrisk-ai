import json
from pathlib import Path

import pandas as pd
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app
from ml.data_ingestion.uci import ARCHIVE_NAME, load_archive
from ml.features.definitions import INPUT_COLUMNS

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def workbook():
    archive = ROOT / "data/raw" / ARCHIVE_NAME
    if not archive.exists():
        pytest.skip("Run make prepare to enable tests using the public dataset")
    return load_archive(archive)


@pytest.fixture(scope="session")
def public_sample(workbook):
    return workbook.iloc[0][INPUT_COLUMNS].to_dict()


@pytest.fixture(scope="session")
def prepared_rows():
    path = ROOT / "data/processed/customers.parquet"
    if not path.exists():
        pytest.skip("Run make prepare to create the split dataset")
    return pd.read_parquet(path)


@pytest.fixture(scope="session")
def active_release():
    root = ROOT / "artifacts"
    marker = root / "active.json"
    if not marker.exists():
        pytest.skip("Train and explicitly promote a model to test the real serving bundle")
    metadata = root / "releases" / json.loads(marker.read_text())["version"] / "evaluation.json"
    assert metadata.is_file()
    return root, json.loads(metadata.read_text())


@pytest.fixture
def client(active_release, tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    with TestClient(
        create_app(
            Settings(
                database_url=url,
                artifacts_dir=active_release[0],
                max_batch_rows=10,
                psi_min_observations=10,
            )
        )
    ) as active:
        yield active
