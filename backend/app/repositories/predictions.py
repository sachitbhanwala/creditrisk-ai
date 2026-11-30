from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.app.models.database import AuditLog, Prediction


def record_predictions(session: Session, rows: list[Prediction]) -> None:
    session.add_all(rows)
    session.flush()
    session.add_all(
        [
            AuditLog(
                prediction_id=row.id,
                request_id=row.request_id,
                event="prediction_created",
                details={
                    "model_version": row.model_version,
                    "source": row.source,
                    "risk": row.risk,
                },
            )
            for row in rows
        ]
    )


def history(
    session: Session,
    page: int,
    page_size: int,
    risk: str | None,
    search: str | None,
    since: date | None,
    until: date | None,
) -> dict:
    query = select(Prediction)
    if risk:
        query = query.where(Prediction.risk == risk)
    if search:
        query = query.where(
            or_(
                Prediction.id.contains(search, autoescape=True),
                Prediction.model_version.contains(search, autoescape=True),
            )
        )
    if since:
        query = query.where(Prediction.created_at >= datetime.combine(since, time.min, UTC))
    if until and until < date.max:
        query = query.where(
            Prediction.created_at < datetime.combine(until + timedelta(days=1), time.min, UTC)
        )
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    rows = session.scalars(
        query.order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {"items": list(rows), "total": total, "page": page, "page_size": page_size}


def overview(session: Session) -> dict:
    total, mean = session.execute(
        select(func.count(Prediction.id), func.avg(Prediction.probability))
    ).one()
    distribution = dict(
        session.execute(select(Prediction.risk, func.count()).group_by(Prediction.risk)).all()
    )
    today = datetime.now(UTC).date()
    first_day = today - timedelta(days=13)
    timestamp = Prediction.created_at
    if session.bind.dialect.name == "postgresql":
        timestamp = func.timezone("UTC", timestamp)
    timestamp_date = func.date(timestamp)
    observed = dict(
        session.execute(
            select(timestamp_date, func.count())
            .where(Prediction.created_at >= datetime.combine(first_day, time.min, UTC))
            .group_by(timestamp_date)
        ).all()
    )
    observed = {str(day): total for day, total in observed.items()}
    trend = [
        {
            "date": (first_day + timedelta(days=i)).isoformat(),
            "count": observed.get((first_day + timedelta(days=i)).isoformat(), 0),
        }
        for i in range(14)
    ]
    return {
        "total": total,
        "average_probability": mean,
        "risk_distribution": distribution,
        "trend": trend,
        "recent": history(session, 1, 5, None, None, None, None)["items"],
    }
