from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from backend.app.schemas.predictions import PredictionSummary, Risk


class Readiness(BaseModel):
    status: Literal["ok"]
    database: Literal["reachable"]
    model_ready: bool


class FeatureDefinition(BaseModel):
    name: str
    label: str
    source: str
    formula: str
    dtype: str
    range: str


class PartitionProfile(BaseModel):
    rows: int
    default_rate: float


class DatasetProfile(BaseModel):
    rows_raw: int
    rows_clean: int
    rows_quarantined: int
    missing_counts: dict[str, int]
    missing_rates: dict[str, float]
    invalid_counts: dict[str, int]
    duplicate_id_rows: int
    duplicate_model_input_rows: int
    duplicate_input_and_label_rows: int
    negative_bill_cells: int
    education_other_rows: int
    undocumented_marriage_rows: int
    default_count: int
    non_default_count: int
    default_rate: float
    dataset_sha256: str
    source: str
    split_seed: int
    splits: dict[str, PartitionProfile]


class RegistryReference(BaseModel):
    name: str
    version: str
    run_id: str
    model_uri: str


class TrainingConfig(BaseModel):
    seed: int
    cv_folds: int
    false_positive_cost: float
    false_negative_cost: float
    risk_rule: dict[str, float]
    promotion: dict[str, float]
    shap_background_size: int
    shap_evaluation_size: int
    shap_permutations: int


class InactiveModel(BaseModel):
    active: Literal[False]


class ActiveModel(BaseModel):
    active: Literal[True]
    version: str
    name: str
    created_at: datetime
    promoted_at: datetime
    dataset: DatasetProfile
    boundaries: list[float]
    registry: RegistryReference
    features: list[FeatureDefinition]
    config: TrainingConfig
    input_columns: list[str]


class DailyCount(BaseModel):
    date: date
    count: int


class ModelSummary(BaseModel):
    version: str
    registry_version: str
    name: str
    roc_auc: float
    pr_auc: float
    brier: float


class Overview(BaseModel):
    total: int
    average_probability: float | None
    risk_distribution: dict[Risk, int]
    trend: list[DailyCount]
    recent: list[PredictionSummary]
    model: ModelSummary | None


class Point(BaseModel):
    x: float
    y: float


class Curves(BaseModel):
    roc: list[Point]
    precision_recall: list[Point]
    calibration: list[Point]


class Metrics(BaseModel):
    count: int
    defaults: int
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float | None
    pr_auc: float | None
    average_precision: float | None
    brier: float
    fpr: float | None
    fnr: float | None
    ks: float | None
    confusion_matrix: list[list[int]]


class MetricsWithCurves(Metrics):
    curves: Curves


class Segment(BaseModel):
    attribute: str
    group: str
    count: int


class ReportedSegment(Segment, Metrics):
    suppressed: Literal[False]


class SuppressedSegment(Segment):
    suppressed: Literal[True]


class Misclassification(BaseModel):
    type: Literal["false_negative", "false_positive"]
    count: int
    mean_probability: float | None
    mean_latest_status: float | None


class RiskBand(BaseModel):
    risk: Risk
    count: int
    mean_probability: float | None
    observed_default_rate: float | None


class HeldOutMetrics(MetricsWithCurves):
    segments: list[ReportedSegment | SuppressedSegment]
    errors: list[Misclassification]
    risk_bands: list[RiskBand]


class Candidate(BaseModel):
    name: str
    parameters: dict[str, float | int | str]
    cv_average_precision: float
    training_seconds: float
    boundaries: list[float]
    validation: MetricsWithCurves
    selected: bool


class Performance(BaseModel):
    version: str
    name: str
    comparison: list[Candidate]
    test: HeldOutMetrics
    boundaries: list[float]


class FeatureImportance(BaseModel):
    feature: str
    label: str
    value: float


class Importance(BaseModel):
    version: str
    items: list[FeatureImportance]


class ProbabilityBucket(BaseModel):
    range: str
    count: int


class ModelDeployment(BaseModel):
    version: str
    name: str
    dataset_sha256: str
    registry_version: str
    promoted_at: datetime


class MonitoringHealth(BaseModel):
    window_days: int
    prediction_volume: int
    sample_size: int
    validation_failures: int
    latency_p50_ms: float | None
    latency_p95_ms: float | None
    missing_rates: dict[str, float]
    probability_distribution: list[ProbabilityBucket]
    risk_distribution: dict[Risk, int]
    model_usage: dict[str, int]
    versions: list[ModelDeployment]
    observed_outcomes: bool


class FeatureDrift(BaseModel):
    feature: str
    label: str
    psi: float
    status: Literal["stable", "warning", "critical"]


class Drift(BaseModel):
    count: int
    minimum: int
    window_days: int
    model_version: str
    warning_threshold: float
    critical_threshold: float
    status: Literal["insufficient_data", "available"]
    features: list[FeatureDrift]
