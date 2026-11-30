export type Risk = 'low' | 'moderate' | 'high' | 'very_high'
export type Assessment = Record<string, number | null>
export type RiskDistribution = Partial<Record<Risk, number>>
export type Point = { x: number; y: number }
export type Prediction = {
  id: string; model_version: string; probability: number; risk: Risk; recommendation: string
  created_at: string; source: 'individual' | 'batch'
}
export type Contribution = { feature: string; label: string; value: number | null; contribution: number }
export type Detail = Prediction & {
  request_id: string; latency_ms: number
  explanation: { baseline: number; summary: string; contributions: Contribution[] }
}
export type Batch = {
  total_rows: number
  items: { row: number; prediction: Detail }[]
  invalid_rows: { row: number; errors: string[] }[]
  risk_distribution: RiskDistribution
}
export type History = { items: Prediction[]; total: number; page: number; page_size: number }
export type Summary = {
  total: number; average_probability: number | null; risk_distribution: RiskDistribution
  trend: { date: string; count: number }[]; recent: Prediction[]
  model: { version: string; registry_version: string; name: string; roc_auc: number; pr_auc: number; brier: number } | null
}
export type MetricSet = {
  count: number; defaults: number; accuracy: number; precision: number; recall: number; f1: number
  roc_auc: number | null; pr_auc: number | null; average_precision: number | null; brier: number
  fpr: number | null; fnr: number | null; ks: number | null; confusion_matrix: number[][]
  curves: { roc: Point[]; precision_recall: Point[]; calibration: Point[] }
}
export type Segment = Partial<MetricSet> & { attribute: string; group: string; count: number; suppressed: boolean }
export type Performance = {
  version: string; name: string; boundaries: number[]
  comparison: { name: string; selected: boolean; validation: MetricSet; cv_average_precision: number;
    parameters: Record<string, number>; training_seconds: number; boundaries: number[] }[]
  test: MetricSet & {
    segments: Segment[]
    errors: { type: string; count: number; mean_probability: number | null; mean_latest_status: number | null }[]
    risk_bands: { risk: Risk; count: number; observed_default_rate: number | null; mean_probability: number | null }[]
  }
}
export type Importance = { version: string; items: { feature: string; label: string; value: number }[] }
export type Feature = { name: string; label: string; source: string; formula: string; dtype: string; range: string }
export type ModelInfo = { active: false } | {
  active: true; version: string; name: string; created_at: string; promoted_at: string
  input_columns: string[]; boundaries: number[]; features: Feature[]
  registry: { name: string; version: string; run_id: string }
  config: {
    seed: number; cv_folds: number; false_positive_cost: number; false_negative_cost: number
    shap_background_size: number; shap_evaluation_size: number; shap_permutations: number
  }
  dataset: {
    source: string; dataset_sha256: string; rows_raw: number; rows_clean: number; rows_quarantined: number
    duplicate_model_input_rows: number; default_rate: number; missing_counts: Record<string, number>
    splits: Record<string, { rows: number; default_rate: number }>
  }
}
export type Health = {
  window_days: number; prediction_volume: number; sample_size: number; validation_failures: number
  latency_p50_ms: number | null; latency_p95_ms: number | null; missing_rates: Record<string, number>
  probability_distribution: { range: string; count: number }[]; model_usage: Record<string, number>
  versions: { version: string; name: string; registry_version: string; dataset_sha256: string; promoted_at: string }[]
  observed_outcomes: boolean; risk_distribution: RiskDistribution
}
export type Drift = {
  status: 'available' | 'insufficient_data'; count: number; minimum: number; window_days: number
  warning_threshold: number; critical_threshold: number; model_version: string
  features: { feature: string; label: string; psi: number; status: 'stable' | 'warning' | 'critical' }[]
}
