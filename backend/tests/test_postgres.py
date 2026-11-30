import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.models.database import AuditLog, CreditHistory, Customer, MonthlyRepayment
from backend.app.repositories.ingest import ingest


@pytest.mark.postgres
def test_postgres_migration_dataset_and_prediction_workflow(
    active_release, prepared_rows, monkeypatch
):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL database")
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    first = ingest(Path("data"))
    assert first["inserted"] in (0, len(prepared_rows))
    assert ingest(Path("data"))["inserted"] == 0
    with TestClient(
        create_app(Settings(database_url=url, artifacts_dir=active_release[0]))
    ) as client:
        assert client.get("/health").status_code == 200
        sample = client.get("/api/v1/model/sample").json()
        reply = client.post("/api/v1/predict", json=sample)
        assert reply.status_code == 201, reply.text
        result = reply.json()
        assert client.get(f"/api/v1/predictions/{result['id']}").json() == result
        assert client.get("/api/v1/analytics/overview").json()["trend"][-1]["count"] >= 1
        with client.app.state.sessions() as session:
            assert session.scalar(select(func.count(Customer.id))) >= len(prepared_rows)
            assert (
                session.scalar(select(func.count(MonthlyRepayment.month_offset)))
                >= len(prepared_rows) * 6
            )
            assert session.scalar(select(func.count(CreditHistory.customer_id))) >= len(
                prepared_rows
            )
            assert session.scalar(select(AuditLog).where(AuditLog.prediction_id == result["id"]))
