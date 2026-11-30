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


@pytest.mark.postgres
def test_hosted_workspace_protects_ui_api_and_prediction_writes(monkeypatch, tmp_path):
    from backend.app.hosted import create_hosted_app

    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL database")
    monkeypatch.setenv("DATABASE_URL", url.replace("postgresql+psycopg://", "postgresql://"))
    monkeypatch.setenv("APP_PASSWORD", "ephemeral-local-test-password")
    monkeypatch.setenv("ARTIFACTS_DIR", "deploy/release")
    monkeypatch.setenv("FRONTEND_DIR", str(tmp_path))
    (tmp_path / "index.html").write_text('<div id="root"></div>')
    (tmp_path / "assets").mkdir()
    command.upgrade(Config("alembic.ini"), "head")

    with TestClient(create_hosted_app()) as client:
        assert client.get("/health").json()["model_ready"] is True
        for path in ("/", "/docs", "/api/v1/predictions", "/api/v1/model/sample"):
            assert client.get(path).status_code == 401
        auth = ("reviewer", "ephemeral-local-test-password")
        assert client.get("/", auth=auth).status_code == 200
        assert client.get("/performance", auth=auth).status_code == 200
        sample = client.get("/api/v1/model/sample", auth=auth).json()
        cross_origin = client.post(
            "/api/v1/predict", auth=auth, json=sample, headers={"Origin": "https://example.org"}
        )
        assert cross_origin.status_code == 403
        same_origin = client.post(
            "/api/v1/predict",
            auth=auth,
            json=sample,
            headers={"Origin": "http://testserver", "Sec-Fetch-Site": "same-origin"},
        )
        assert same_origin.status_code == 201, same_origin.text
        assert same_origin.json()["explanation"]["contributions"]
