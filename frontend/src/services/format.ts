import type { Risk } from './types'

export const risks: Risk[] = ['low', 'moderate', 'high', 'very_high']
export const riskNames: Record<Risk, string> = {
  low: 'Low', moderate: 'Moderate', high: 'High', very_high: 'Very high',
}
export const riskColors: Record<Risk, string> = {
  low: '#168268', moderate: '#ca9237', high: '#d2674d', very_high: '#a83f58',
}
export const modelNames: Record<string, string> = {
  dummy: 'Dummy baseline', logistic_regression: 'Logistic regression',
  random_forest: 'Random forest', xgboost: 'XGBoost',
}

export const pct = (value?: number | null, decimals = 1) => value == null ? '—' :
  new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: decimals,
    minimumFractionDigits: decimals }).format(value)
export const decimal = (value?: number | null, digits = 3) => value == null ? '—' : value.toFixed(digits)
export const count = (value: number) => value.toLocaleString('en')
export const dateTime = (value: string) => new Date(value).toLocaleString(undefined, {
  dateStyle: 'medium', timeStyle: 'short',
})
export const shortDate = (value: string) => new Date(value + 'T12:00:00Z').toLocaleDateString(
  'en', { month: 'short', day: 'numeric', timeZone: 'UTC' },
)
export const months = Array.from({ length: 6 }, (_, i) => i + 1)
export const inputColumns = ['credit_limit', ...['bill', 'payment', 'status'].flatMap(field =>
  months.map(month => field + '_' + month))]
