-- Assessment volume and mean probability by active release and UTC day.
SELECT timezone('UTC', p.created_at)::date AS utc_day,
       p.model_version, m.name, count(*) AS assessments,
       round(avg(p.probability)::numeric, 4) AS mean_probability
FROM predictions p
INNER JOIN model_versions m ON m.version = p.model_version
GROUP BY 1, 2, 3
ORDER BY 1 DESC, 2;

-- LEFT JOIN retains model versions that have no predictions.
SELECT m.version, m.registry_version, m.promoted_at, count(p.id) AS predictions
FROM model_versions m
LEFT JOIN predictions p ON p.model_version = m.version
GROUP BY m.version, m.registry_version, m.promoted_at
ORDER BY m.promoted_at DESC;

-- Cohort default rate by history length and model-independent observed outcomes.
WITH repayment_summary AS (
  SELECT customer_id, count(*) FILTER (WHERE repayment_status > 0) AS delayed_months
  FROM monthly_repayments
  GROUP BY customer_id
)
SELECT r.delayed_months, count(*) AS accounts,
       round(avg(h.defaulted)::numeric, 4) AS observed_default_rate
FROM repayment_summary r
JOIN credit_history h USING (customer_id)
GROUP BY r.delayed_months
ORDER BY r.delayed_months;
