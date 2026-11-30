-- Exactly six unique statement offsets per loaded public account.
SELECT c.id, count(r.month_offset) AS statements
FROM customers c LEFT JOIN monthly_repayments r ON r.customer_id = c.id
GROUP BY c.id
HAVING count(r.month_offset) <> 6;

-- Source and split totals as an import reconciliation.
SELECT c.dataset_sha256, c.split, count(*) AS rows,
       sum(h.defaulted) AS defaults, min(h.credit_limit) AS minimum_limit
FROM customers c JOIN credit_history h ON h.customer_id = c.id
GROUP BY c.dataset_sha256, c.split
ORDER BY c.dataset_sha256, c.split;

-- Should return zero rows. Exactly one creation event per stored prediction.
SELECT p.id, count(a.id) AS creation_events
FROM predictions p
LEFT JOIN audit_logs a ON a.prediction_id = p.id
  AND a.event = 'prediction_created' AND a.request_id = p.request_id
GROUP BY p.id
HAVING count(a.id) <> 1;
