from collections import Counter
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import func, select

from backend.app.models.database import AuditLog, ModelVersion, Prediction
from ml.features.definitions import FEATURES, INPUT_COLUMNS
from ml.monitoring.psi import distribution, psi


def cutoff(settings) -> datetime:
    return datetime.now(UTC) - timedelta(days=settings.monitoring_days)


def health(session, settings) -> dict:
    since = cutoff(settings)
    rows = session.execute(
        select(Prediction.latency_ms, Prediction.missing_fields, Prediction.probability)
        .where(Prediction.created_at >= since)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .limit(settings.monitoring_sample_limit)
    ).all()
    total = session.scalar(
        select(func.count()).select_from(Prediction).where(Prediction.created_at >= since)
    )
    versions = session.scalars(select(ModelVersion).order_by(ModelVersion.promoted_at.desc())).all()
    usage = session.execute(
        select(Prediction.model_version, func.count())
        .where(Prediction.created_at >= since)
        .group_by(Prediction.model_version)
    ).all()
    risks = session.execute(
        select(Prediction.risk, func.count())
        .where(Prediction.created_at >= since)
        .group_by(Prediction.risk)
    ).all()
    events = session.scalars(
        select(AuditLog.details).where(
            AuditLog.event == "validation_failed", AuditLog.created_at >= since
        )
    )
    missing = Counter(field for row in rows for field in row.missing_fields)
    latencies = [row.latency_ms for row in rows]
    probabilities = [row.probability for row in rows]
    counts, edges = np.histogram(probabilities, bins=10, range=(0, 1))
    return {
        "window_days": settings.monitoring_days,
        "prediction_volume": total,
        "sample_size": len(rows),
        "validation_failures": sum(event.get("count", 1) for event in events),
        "latency_p50_ms": float(np.median(latencies)) if latencies else None,
        "latency_p95_ms": float(np.quantile(latencies, 0.95)) if latencies else None,
        "missing_rates": {field: missing[field] / len(rows) for field in INPUT_COLUMNS}
        if rows
        else {},
        "probability_distribution": [
            {"range": f"{a:.0%}–{b:.0%}", "count": int(c)}
            for a, b, c in zip(edges, edges[1:], counts)
        ]
        if rows
        else [],
        "model_usage": dict(usage),
        "risk_distribution": dict(risks),
        "versions": [
            {
                "version": v.version,
                "name": v.name,
                "dataset_sha256": v.dataset_sha256,
                "registry_version": v.registry_version,
                "promoted_at": v.promoted_at,
            }
            for v in versions
        ],
        "observed_outcomes": False,
    }


def drift(session, settings, meta: dict) -> dict:
    observed = session.scalars(
        select(Prediction.engineered)
        .where(
            Prediction.created_at >= cutoff(settings), Prediction.model_version == meta["version"]
        )
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .limit(settings.monitoring_sample_limit)
    ).all()
    metadata = {
        "count": len(observed),
        "minimum": settings.psi_min_observations,
        "window_days": settings.monitoring_days,
        "model_version": meta["version"],
        "warning_threshold": settings.psi_warning,
        "critical_threshold": settings.psi_critical,
    }
    if len(observed) < settings.psi_min_observations:
        return {**metadata, "status": "insufficient_data", "features": []}
    features = pd.DataFrame(observed, dtype=float)
    results = []
    for key, reference in meta["reference"].items():
        value = psi(reference["counts"], distribution(features[key], reference["cuts"]).tolist())
        level = (
            "critical"
            if value >= settings.psi_critical
            else "warning"
            if value >= settings.psi_warning
            else "stable"
        )
        results.append({"feature": key, "label": FEATURES[key][0], "psi": value, "status": level})
    return {
        **metadata,
        "status": "available",
        "features": sorted(results, key=lambda row: -row["psi"]),
    }
