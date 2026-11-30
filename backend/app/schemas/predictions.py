from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ml.features.definitions import BILLS, PAYMENTS, STATUSES

Money = Annotated[float, Field(ge=-1e9, le=1e9, allow_inf_nan=False)]
Payment = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Status = Annotated[int, Field(ge=-2, le=8)]
Risk = Literal["low", "moderate", "high", "very_high"]


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    credit_limit: Annotated[float, Field(ge=0.01, le=1e9, allow_inf_nan=False)]
    bill_1: Money | None
    bill_2: Money | None
    bill_3: Money | None
    bill_4: Money | None
    bill_5: Money | None
    bill_6: Money | None
    payment_1: Payment | None
    payment_2: Payment | None
    payment_3: Payment | None
    payment_4: Payment | None
    payment_5: Payment | None
    payment_6: Payment | None
    status_1: Status | None
    status_2: Status | None
    status_3: Status | None
    status_4: Status | None
    status_5: Status | None
    status_6: Status | None

    def model_post_init(self, _):
        for columns in (BILLS, PAYMENTS, STATUSES):
            if all(getattr(self, column) is None for column in columns):
                raise ValueError(
                    f"Provide an observed value for {columns[0].split('_')[0]} history"
                )


class Contribution(BaseModel):
    feature: str
    label: str
    value: float | None
    contribution: float


class Explanation(BaseModel):
    baseline: float
    contributions: list[Contribution]
    summary: str


class PredictionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    model_version: str
    probability: float
    risk: Risk
    recommendation: str
    created_at: datetime
    source: Literal["individual", "batch"]

    @field_validator("created_at")
    @classmethod
    def normalize_timezone(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class PredictionDetail(PredictionSummary):
    request_id: str
    latency_ms: float
    explanation: Explanation


class History(BaseModel):
    items: list[PredictionSummary]
    total: int
    page: int
    page_size: int


class BatchResult(BaseModel):
    row: int
    prediction: PredictionDetail


class RowError(BaseModel):
    row: int
    errors: list[str]


class BatchResponse(BaseModel):
    total_rows: int
    items: list[BatchResult]
    invalid_rows: list[RowError]
    risk_distribution: dict[Risk, int]
