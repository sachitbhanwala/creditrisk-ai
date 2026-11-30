from collections import Counter
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from backend.app.core.errors import ServiceError
from backend.app.models.database import AuditLog, Prediction
from backend.app.monitoring.stats import drift, health
from backend.app.repositories.predictions import history, overview, record_predictions
from backend.app.schemas.analytics import (
    ActiveModel,
    Drift,
    Importance,
    InactiveModel,
    MonitoringHealth,
    Overview,
    Performance,
)
from backend.app.schemas.predictions import (
    Assessment,
    BatchResponse,
    History,
    PredictionDetail,
    Risk,
)
from backend.app.services.csv import parse_csv
from ml.features.definitions import INPUT_COLUMNS

router = APIRouter(prefix="/api/v1")


def session_for(request: Request):
    with request.app.state.sessions() as session:
        yield session


DB = Annotated[Session, Depends(session_for)]


@router.get("/model/info", response_model=ActiveModel | InactiveModel, tags=["Model"])
def model_info(request: Request):
    runtime = request.app.state.runtime
    if runtime.metadata is None:
        return {"active": False}
    meta = runtime.metadata
    return {
        "active": True,
        "promoted_at": runtime.promoted_at,
        **{
            key: meta[key]
            for key in (
                "version",
                "name",
                "created_at",
                "dataset",
                "boundaries",
                "registry",
                "features",
                "config",
            )
        },
        "input_columns": INPUT_COLUMNS,
    }


@router.get("/model/sample", response_model=Assessment, tags=["Model"])
def sample(request: Request):
    return request.app.state.runtime.require_metadata()["sample"]


@router.post("/predict", response_model=PredictionDetail, status_code=201, tags=["Predictions"])
def predict(assessment: Assessment, request: Request, session: DB):
    rows = request.app.state.runtime.score([assessment], request.state.request_id, "individual")
    record_predictions(session, rows)
    session.commit()
    return rows[0]


@router.post(
    "/predict/batch",
    response_model=BatchResponse,
    tags=["Predictions"],
    openapi_extra={
        "requestBody": {"required": True, "content": {"text/csv": {"schema": {"type": "string"}}}}
    },
)
async def batch(request: Request):
    settings = request.app.state.settings
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type != "text/csv":
        raise ServiceError(
            415, "invalid_content_type", "Send a UTF-8 CSV with Content-Type text/csv"
        )
    payload = await request.body()
    return await run_in_threadpool(process_batch, request, payload, settings.max_batch_rows)


def process_batch(request: Request, payload: bytes, max_rows: int) -> dict:
    runtime = request.app.state.runtime
    runtime.require_metadata()
    valid, invalid = parse_csv(payload, max_rows)
    request_id = request.state.request_id
    predictions = runtime.score([item for _, item in valid], request_id, "batch") if valid else []
    with request.app.state.sessions.begin() as session:
        record_predictions(session, predictions)
        if invalid:
            session.add(
                AuditLog(
                    event="validation_failed",
                    request_id=request_id,
                    details={"count": len(invalid), "reason": "invalid_batch_rows"},
                )
            )
    return {
        "total_rows": len(valid) + len(invalid),
        "items": [
            {"row": index, "prediction": prediction}
            for (index, _), prediction in zip(valid, predictions)
        ],
        "invalid_rows": invalid,
        "risk_distribution": dict(Counter(prediction.risk for prediction in predictions)),
    }


@router.get("/predictions", response_model=History, tags=["Predictions"])
def list_predictions(
    session: DB,
    page: Annotated[int, Query(ge=1, le=100000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    risk: Risk | None = None,
    search: Annotated[str | None, Query(max_length=110)] = None,
    since: date | None = None,
    until: date | None = None,
):
    if since and until and since > until:
        raise ServiceError(422, "invalid_date_range", "Start date must be on or before end date")
    return history(session, page, page_size, risk, search, since, until)


@router.get("/predictions/{id}", response_model=PredictionDetail, tags=["Predictions"])
def get_prediction(id: UUID, session: DB):
    prediction = session.get(Prediction, str(id))
    if prediction is None:
        raise ServiceError(404, "prediction_not_found", "Assessment ID was not found")
    return prediction


@router.get("/analytics/overview", response_model=Overview, tags=["Analytics"])
def dashboard(request: Request, session: DB):
    stats = overview(session)
    meta = request.app.state.runtime.metadata
    stats["model"] = (
        {
            "version": meta["version"],
            "name": meta["name"],
            "registry_version": meta["registry"]["version"],
            "roc_auc": meta["test"]["roc_auc"],
            "pr_auc": meta["test"]["pr_auc"],
            "brier": meta["test"]["brier"],
        }
        if meta
        else None
    )
    return stats


@router.get("/analytics/model-performance", response_model=Performance, tags=["Analytics"])
def performance(request: Request):
    meta = request.app.state.runtime.require_metadata()
    return {key: meta[key] for key in ("version", "name", "comparison", "test", "boundaries")}


@router.get("/analytics/feature-importance", response_model=Importance, tags=["Analytics"])
def importance(request: Request):
    meta = request.app.state.runtime.require_metadata()
    return {"version": meta["version"], "items": meta["global_importance"]}


@router.get("/monitoring/drift", response_model=Drift, tags=["Monitoring"])
def monitor_drift(request: Request, session: DB):
    meta = request.app.state.runtime.require_metadata()
    return drift(session, request.app.state.settings, meta)


@router.get("/monitoring/health", response_model=MonitoringHealth, tags=["Monitoring"])
def monitor_health(request: Request, session: DB):
    return health(session, request.app.state.settings)
