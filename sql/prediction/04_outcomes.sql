-- A purchase at scoring_at belongs to the outcome; a purchase at the exclusive
-- 60-day end does not. Invoice grain prevents line multiplication.
DROP TABLE IF EXISTS prediction.observed_outcomes;
CREATE TABLE prediction.observed_outcomes AS
SELECT s.customer_id, s.scoring_at,
       s.scoring_at + interval '60 days' AS outcome_end_exclusive,
       min(h.first_line_timestamp) AS first_outcome_purchase_at,
       count(h.invoice_key) AS outcome_purchase_invoices,
       CASE WHEN count(h.invoice_key) > 0 THEN 1 ELSE 0 END AS repeat_purchase_60d
FROM prediction.snapshot_features AS s
LEFT JOIN prediction.purchase_invoices AS h
  ON h.customer_id = s.customer_id
 AND h.first_line_timestamp >= s.scoring_at
 AND h.first_line_timestamp < s.scoring_at + interval '60 days'
GROUP BY s.customer_id, s.scoring_at;
CREATE UNIQUE INDEX observed_outcomes_key
    ON prediction.observed_outcomes (customer_id, scoring_at);

DROP TABLE IF EXISTS prediction.split_membership;
CREATE TABLE prediction.split_membership AS
SELECT s.customer_id, s.scoring_at, d.split_name
FROM prediction.snapshot_features AS s
JOIN prediction.scoring_dates AS d USING (scoring_at);
CREATE UNIQUE INDEX split_membership_key
    ON prediction.split_membership (customer_id, scoring_at);
