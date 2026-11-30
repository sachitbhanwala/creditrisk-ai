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
    from authlib.integrations.base_client import OAuthError
    from fastapi.responses import RedirectResponse

    from backend.app import hosted

    class Google:
        claims = {"email": "reviewer@example.com", "email_verified": True, "sub": "user-123"}

        async def authorize_redirect(self, request, redirect_uri, *, prompt):
            assert redirect_uri == "https://testserver/auth/google/callback"
            assert prompt == "select_account"
            request.session["test_state"] = "matching"
            return RedirectResponse("https://accounts.google.com/")

        async def authorize_access_token(self, request):
            state = request.session.pop("test_state", None)
            if not state or state != request.query_params.get("state"):
                raise OAuthError("mismatching_state")
            return {"id_token": "test-signed-identity", "userinfo": self.claims}

    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL database")
    monkeypatch.setenv("DATABASE_URL", url.replace("postgresql+psycopg://", "postgresql://"))
    monkeypatch.setenv("APP_PUBLIC_URL", "https://testserver")
    monkeypatch.setenv("APP_SESSION_SECRET", "test-only-session-key-with-32-characters")
    monkeypatch.setenv("GOOGLE_ALLOWED_EMAILS", " Reviewer@Example.com ")
    monkeypatch.setenv("ARTIFACTS_DIR", "deploy/release")
    monkeypatch.setenv("FRONTEND_DIR", str(tmp_path))
    (tmp_path / "index.html").write_text('<div id="root"></div>')
    (tmp_path / "sign-in.html").write_text(
        Path("frontend/public/sign-in.html").read_text(encoding="utf-8")
    )
    (tmp_path / "assets").mkdir()
    command.upgrade(Config("alembic.ini"), "head")
    provider = Google()
    monkeypatch.setattr(hosted, "google_client", lambda: provider)

    with TestClient(hosted.create_hosted_app(), base_url="https://testserver") as client:
        assert client.get("/health").json()["model_ready"] is True
        landing = client.get("/", follow_redirects=False)
        assert landing.status_code == 303
        assert landing.headers["location"] == "/login"
        assert "Sign in with Google" in client.get("/login").text
        for path in ("/docs", "/api/v1/predictions", "/api/v1/model/sample"):
            result = client.get(path)
            assert result.status_code == 401
            assert "www-authenticate" not in result.headers

        client.get("/auth/google", follow_redirects=False)
        invalid = client.get("/auth/google/callback?state=wrong", follow_redirects=False)
        assert invalid.headers["location"] == "/login?error=failed"

        provider.claims = {**provider.claims, "email": "outsider@example.com"}
        client.get("/auth/google", follow_redirects=False)
        denied = client.get("/auth/google/callback?state=matching", follow_redirects=False)
        assert denied.headers["location"] == "/login?error=unapproved"
        assert client.get("/api/v1/predictions").status_code == 401

        provider.claims = {
            **provider.claims,
            "email": "reviewer@example.com",
            "email_verified": False,
        }
        client.get("/auth/google", follow_redirects=False)
        unverified = client.get("/auth/google/callback?state=matching", follow_redirects=False)
        assert unverified.headers["location"] == "/login?error=unapproved"

        provider.claims = {**provider.claims, "email_verified": True}
        client.get("/auth/google?next=/performance", follow_redirects=False)
        accepted = client.get("/auth/google/callback?state=matching", follow_redirects=False)
        assert accepted.headers["location"] == "/performance"
        cookie = accepted.headers["set-cookie"].lower()
        assert "__host-creditrisk-session=" in cookie
        assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
        assert client.get("/performance").status_code == 200
        sample = client.get("/api/v1/model/sample").json()
        cross_origin = client.post(
            "/api/v1/predict", json=sample, headers={"Origin": "https://example.org"}
        )
        assert cross_origin.status_code == 403
        same_origin = client.post(
            "/api/v1/predict",
            json=sample,
            headers={"Origin": "https://testserver", "Sec-Fetch-Site": "same-origin"},
        )
        assert same_origin.status_code == 201, same_origin.text
        assert same_origin.json()["explanation"]["contributions"]

        logout = client.post("/auth/logout", follow_redirects=False)
        assert logout.headers["location"] == "/login"
        assert client.get("/api/v1/predictions").status_code == 401
