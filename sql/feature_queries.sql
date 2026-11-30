-- Rolling three-statement repayment average, in chronological order.
-- Month offset 6 is oldest. The first two observations use a shorter window.
SELECT r.customer_id, r.month_offset, r.bill_amount, r.payment_amount,
       avg(r.payment_amount) OVER (
         PARTITION BY r.customer_id ORDER BY r.month_offset DESC
         ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
       ) AS rolling_payment,
       lag(r.repayment_status) OVER (
         PARTITION BY r.customer_id ORDER BY r.month_offset DESC
       ) AS previous_status
FROM monthly_repayments r
ORDER BY r.customer_id, r.month_offset DESC
LIMIT 60;

-- Recent minus oldest utilization and payment trend. NULLIF protects the denominator.
WITH per_customer AS (
  SELECT r.customer_id,
         avg(greatest(r.bill_amount, 0)) FILTER (WHERE month_offset <= 3) AS recent_bill,
         avg(greatest(r.bill_amount, 0)) FILTER (WHERE month_offset > 3) AS older_bill,
         avg(payment_amount) FILTER (WHERE month_offset <= 3) AS recent_payment,
         avg(payment_amount) FILTER (WHERE month_offset > 3) AS older_payment
  FROM monthly_repayments r
  GROUP BY r.customer_id
)
SELECT p.customer_id, (recent_bill - older_bill) / NULLIF(h.credit_limit, 0) AS utilization_trend,
       recent_payment - older_payment AS repayment_trend,
       (e.features ->> 'utilization_trend')::double precision AS stored_utilization_trend
FROM per_customer p
JOIN credit_history h USING (customer_id)
LEFT JOIN engineered_features e USING (customer_id)
ORDER BY p.customer_id
LIMIT 30;
