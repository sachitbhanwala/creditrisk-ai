# Feature dictionary

Month 1 is the most recent statement and month 6 is the oldest. All financial amounts use NT dollars. The feature function preserves signed bills and derives positive balances for utilization. Ratios use a positive observed denominator and otherwise stay missing. Learned medians come from fitting rows only.

| Feature | Description | Source inputs | Calculation | Type | Expected range |
| --- | --- | --- | --- | --- | --- |
| `credit_limit` | Credit limit | credit_limit | Original limit in NT dollars | float64 | (0, ∞) |
| `credit_utilization` | Latest utilization | bill_1, credit_limit | max(latest bill, 0) / credit limit | float64 | [0, ∞) |
| `average_bill` | Average monthly bill | bill_1, bill_2, bill_3, bill_4, bill_5, bill_6 | Mean reported statement balance in NT dollars | float64 | Unbounded |
| `average_payment` | Average monthly payment | payment_1, payment_2, payment_3, payment_4, payment_5, payment_6 | Mean reported payment in NT dollars | float64 | [0, ∞) |
| `payment_to_bill` | Payment-to-bill ratio | Bills and payments, months 1–6 | Sum of payments / sum of positive bills across observed pairs | float64 | [0, ∞) |
| `delayed_months` | Delayed repayment months | status_1, status_2, status_3, status_4, status_5, status_6 | Count of reported repayment statuses greater than zero | float64 | [0, 6] |
| `maximum_delay` | Maximum repayment delay | status_1, status_2, status_3, status_4, status_5, status_6 | Highest reported status, floored at zero | float64 | [0, 8] |
| `recent_status` | Latest repayment status | status_1 | Most recent reported UCI repayment status code | float64 | [-2, 8] |
| `recent_delayed_months` | Recent delayed months | status_1, status_2, status_3 | Count of positive statuses in months 1–3 | float64 | [0, 3] |
| `outstanding_balance` | Estimated latest unpaid balance | bill_1, payment_1 | max(latest bill − latest payment, 0), in NT dollars | float64 | [0, ∞) |
| `payment_consistency` | Payment consistency | payment_1, payment_2, payment_3, payment_4, payment_5, payment_6 | Observed fraction of months with a positive payment | float64 | [0, 1] |
| `bill_volatility` | Bill amount volatility | bill_1, bill_2, bill_3, bill_4, bill_5, bill_6 | Population standard deviation of observed bills | float64 | [0, ∞) |
| `repayment_trend` | Repayment trend | payment_1, payment_2, payment_3, payment_4, payment_5, payment_6 | Mean payment in months 1–3 minus mean in months 4–6 | float64 | Unbounded |
| `utilization_trend` | Utilization trend | Bills, months 1–6, and credit limit | Mean positive balance in months 1–3 minus months 4–6, divided by limit | float64 | Unbounded |
| `missed_payment_months` | Months with missed payments | Bills, payments and statuses, months 1–6 | Count of months with a positive bill, zero payment and positive status | float64 | [0, 6] |
| `average_status` | Average historical repayment status | status_1, status_2, status_3, status_4, status_5, status_6 | Mean observed repayment status code | float64 | [-2, 8] |
