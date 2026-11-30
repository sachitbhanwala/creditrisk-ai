from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Dataset(Base):
    __tablename__ = "datasets"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(300))
    profile: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_sha256: Mapped[str] = mapped_column(ForeignKey("datasets.sha256"), index=True)
    split: Mapped[str] = mapped_column(String(12))


class CreditHistory(Base):
    __tablename__ = "credit_history"
    __table_args__ = (CheckConstraint("credit_limit > 0"), CheckConstraint("defaulted in (0, 1)"))
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), primary_key=True)
    credit_limit: Mapped[int] = mapped_column(Integer)
    defaulted: Mapped[int] = mapped_column(SmallInteger)


class MonthlyRepayment(Base):
    __tablename__ = "monthly_repayments"
    __table_args__ = (
        CheckConstraint("month_offset between 1 and 6"),
        CheckConstraint("payment_amount >= 0"),
        CheckConstraint("repayment_status between -2 and 8"),
    )
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), primary_key=True)
    month_offset: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    bill_amount: Mapped[int] = mapped_column(Integer)
    payment_amount: Mapped[int] = mapped_column(Integer)
    repayment_status: Mapped[int] = mapped_column(SmallInteger)


class EngineeredFeatures(Base):
    __tablename__ = "engineered_features"
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), primary_key=True)
    features: Mapped[dict] = mapped_column(JSON)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    version: Mapped[str] = mapped_column(String(110), primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    dataset_sha256: Mapped[str] = mapped_column(String(64))
    registry_version: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    promoted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("probability between 0 and 1"),
        CheckConstraint("risk in ('low', 'moderate', 'high', 'very_high')"),
        Index("ix_predictions_model_recent", "model_version", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), index=True)
    model_version: Mapped[str] = mapped_column(ForeignKey("model_versions.version"))
    probability: Mapped[float] = mapped_column(Float)
    risk: Mapped[str] = mapped_column(String(20), index=True)
    recommendation: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    latency_ms: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(12))
    missing_fields: Mapped[list] = mapped_column(JSON)
    engineered: Mapped[dict] = mapped_column(JSON)
    explanation: Mapped[dict] = mapped_column(JSON)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prediction_id: Mapped[str | None] = mapped_column(ForeignKey("predictions.id"), index=True)
    request_id: Mapped[str] = mapped_column(String(36), index=True)
    event: Mapped[str] = mapped_column(String(40), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    details: Mapped[dict] = mapped_column(JSON)
