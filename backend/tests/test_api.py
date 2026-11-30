import csv
from datetime import UTC, datetime
from io import StringIO

import pytest
from sqlalchemy import func, select

from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.models.database import AuditLog, Prediction
from ml.features.definitions import FEATURE_COLUMNS, INPUT_COLUMNS


def csv_body(*rows):
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=INPUT_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def check_detail(detail):
    assert 0 < detail["probability"] < 1
    assert detail["risk"] in {"low", "moderate", "high", "very_high"}
    assert detail["recommendation"]
    assert detail["model_version"]
    assert datetime.fromisoformat(detail["created_at"]).utcoffset().total_seconds() == 0
    explanation = detail["explanation"]
    assert {row["feature"] for row in explanation["contributions"]} == set(FEATURE_COLUMNS)
    assert explanation["baseline"] + sum(
        row["contribution"] for row in explanation["contributions"]
    ) == pytest.approx(detail["probability"], abs=1e-7)


def test_individual_prediction_and_audit(client):
    meta = client.get("/api/v1/model/info").json()
    assert meta["active"]
    assert client.get("/health").json()["model_ready"]
    sample = client.get("/api/v1/model/sample").json()
    response = client.post("/api/v1/predict", json=sample)
    assert response.status_code == 201, response.text
    detail = response.json()
    check_detail(detail)
    assert response.headers["X-Request-ID"] == detail["request_id"]
    assert detail["model_version"] == meta["version"]
    saved = client.get(f"/api/v1/predictions/{detail['id']}").json()
    assert saved == detail
    today = datetime.now(UTC).date().isoformat()
    history = client.get(
        "/api/v1/predictions",
        params={
            "risk": detail["risk"],
            "search": detail["id"][:10],
            "since": today,
            "until": today,
            "page_size": 1,
        },
    ).json()
    assert history["total"] == 1
    assert history["items"][0]["id"] == detail["id"]
    overview = client.get("/api/v1/analytics/overview").json()
    assert overview["total"] == sum(row["count"] for row in overview["trend"]) == 1
    assert overview["average_probability"] == detail["probability"]
    with client.app.state.sessions() as session:
        audit = session.scalar(select(AuditLog).where(AuditLog.prediction_id == detail["id"]))
        assert audit.request_id == detail["request_id"]


def test_partial_batch_audit_and_monitoring(client):
    sample = client.get("/api/v1/model/sample").json()
    sample["bill_1"] = None
    payload = csv_body(sample, {**sample, "payment_2": -80}, {**sample, "status_1": "invalid"})
    reply = client.post(
        "/api/v1/predict/batch", content=payload, headers={"Content-Type": "text/csv"}
    )
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["total_rows"] == 3
    assert [row["row"] for row in body["invalid_rows"]] == [3, 4]
    check_detail(body["items"][0]["prediction"])
    health = client.get("/api/v1/monitoring/health").json()
    assert health["prediction_volume"] == 1
    assert health["validation_failures"] == 2
    assert health["missing_rates"]["bill_1"] == 1
    assert health["latency_p95_ms"] > 0
    assert client.get("/api/v1/monitoring/drift").json()["status"] == "insufficient_data"

    enough = client.post(
        "/api/v1/predict/batch",
        content=csv_body(*[sample] * 9),
        headers={"Content-Type": "text/csv"},
    )
    assert enough.status_code == 200, enough.text
    drift = client.get("/api/v1/monitoring/drift").json()
    assert drift["status"] == "available"
    assert drift["count"] == 10
    assert len(drift["features"]) == len(FEATURE_COLUMNS)
    assert any(row["psi"] > 0 for row in drift["features"])


def test_validation_and_error_envelopes(client):
    sample = client.get("/api/v1/model/sample").json()
    bad_inputs = [
        {**sample, "credit_limit": 0},
        {**sample, "status_2": 1.5},
        {**sample, "age": 20},
        {**sample, **{f"bill_{i}": None for i in range(1, 7)}},
    ]
    for invalid in bad_inputs:
        reply = client.post("/api/v1/predict", json=invalid)
        assert reply.status_code == 422, reply.text
        assert reply.json()["request_id"] == reply.headers["X-Request-ID"]
    conditions = [
        (b"column\n0\n", "text/csv", 422, "invalid_csv_header"),
        (b"\xff", "text/csv", 422, "malformed_csv"),
        (csv_body(*[sample] * 11), "text/csv", 413, "too_many_rows"),
        (b"x" * (262144 + 1), "text/csv", 413, "body_too_large"),
        (b"{}", "application/json", 415, "invalid_content_type"),
    ]
    for payload, content_type, status, code in conditions:
        response = client.post(
            "/api/v1/predict/batch", content=payload, headers={"Content-Type": content_type}
        )
        assert response.status_code == status, response.text
        assert response.json()["error"]["code"] == code
    assert client.get("/api/v1/predictions/not-a-uuid").status_code == 422
    assert client.get("/api/v1/predictions/a71be3c0-e26c-4b34-adcf-21fe3b72c087").status_code == 404
    assert client.get("/api/v1/predictions?since=2025-01-01&until=2024-01-01").status_code == 422
    assert client.get("/missing").json()["error"]["code"] == "http_error"
    with client.app.state.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Prediction)) == 0
        assert session.scalar(select(func.count()).select_from(AuditLog)) == len(bad_inputs) + len(
            conditions
        )


def test_model_analytics_has_real_evaluation(client):
    evaluation = client.get("/api/v1/analytics/model-performance").json()
    assert len(evaluation["comparison"]) == 4
    assert sum(model["selected"] for model in evaluation["comparison"]) == 1
    assert evaluation["test"]["count"] == sum(
        sum(row) for row in evaluation["test"]["confusion_matrix"]
    )
    assert evaluation["test"]["segments"]
    importance = client.get("/api/v1/analytics/feature-importance").json()
    assert importance["version"] == evaluation["version"]
    assert len(importance["items"]) == len(FEATURE_COLUMNS)
    assert client.get("/openapi.json").status_code == 200


def test_missing_model_returns_503_for_valid_prediction(public_sample, tmp_path):
    from fastapi.testclient import TestClient

    app = create_app(
        Settings(database_url=f"sqlite:///{tmp_path / 'unused.db'}", artifacts_dir=tmp_path)
    )
    with TestClient(app) as client:
        assert client.get("/api/v1/model/info").json() == {"active": False}
        assert client.post("/api/v1/predict", json=public_sample).status_code == 503
