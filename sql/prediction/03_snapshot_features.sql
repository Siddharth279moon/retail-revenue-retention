-- Feature generation uses only historical purchases and posted credits. It
-- cannot read outcomes. Separate aggregates prevent line-join multiplication.
DROP TABLE IF EXISTS prediction.snapshot_features;
CREATE TABLE prediction.snapshot_features AS
WITH eligible AS (
    SELECT d.scoring_at, h.customer_id
    FROM prediction.scoring_dates AS d
    JOIN prediction.purchase_invoices AS h
      ON h.first_line_timestamp >= d.scoring_at - interval '90 days'
     AND h.first_line_timestamp < d.scoring_at
    GROUP BY d.scoring_at, h.customer_id
), sequenced_invoices AS (
    SELECT h.*, lag(h.first_line_timestamp) OVER
           (PARTITION BY h.customer_id ORDER BY h.first_line_timestamp, h.invoice_key)
           AS previous_purchase_at
    FROM prediction.purchase_invoices AS h
), invoice_features AS (
    SELECT e.customer_id, e.scoring_at,
           max(h.first_line_timestamp) AS last_purchase_at,
           min(h.first_line_timestamp) AS first_observed_purchase_at,
           max(h.last_line_timestamp) AS max_invoice_line_at,
           count(*) FILTER (WHERE h.first_line_timestamp >= e.scoring_at - interval '30 days') AS purchase_invoices_30d,
           count(*) FILTER (WHERE h.first_line_timestamp >= e.scoring_at - interval '60 days') AS purchase_invoices_60d,
           count(*) FILTER (WHERE h.first_line_timestamp >= e.scoring_at - interval '90 days') AS purchase_invoices_90d,
           coalesce(sum(h.gross_merchandise_amount) FILTER
               (WHERE h.first_line_timestamp >= e.scoring_at - interval '30 days'), 0) AS gross_purchase_sales_30d,
           coalesce(sum(h.gross_merchandise_amount) FILTER
               (WHERE h.first_line_timestamp >= e.scoring_at - interval '60 days'), 0) AS gross_purchase_sales_60d,
           coalesce(sum(h.gross_merchandise_amount) FILTER
               (WHERE h.first_line_timestamp >= e.scoring_at - interval '90 days'), 0) AS gross_purchase_sales_90d,
           count(h.previous_purchase_at) AS purchase_gap_observations,
           avg(extract(epoch FROM (h.first_line_timestamp - h.previous_purchase_at)) / 86400)
               AS typical_purchase_gap_days
    FROM eligible AS e
    JOIN sequenced_invoices AS h
      ON h.customer_id = e.customer_id AND h.first_line_timestamp < e.scoring_at
    GROUP BY e.customer_id, e.scoring_at
), product_features AS (
    SELECT e.customer_id, e.scoring_at,
           count(DISTINCT p.stock_code) AS distinct_products_90d,
           max(p.posted_at) AS max_product_line_at
    FROM eligible AS e
    LEFT JOIN prediction.purchase_product_lines AS p
      ON p.customer_id = e.customer_id
     AND p.posted_at >= e.scoring_at - interval '90 days'
     AND p.posted_at < e.scoring_at
    GROUP BY e.customer_id, e.scoring_at
), credit_features AS (
    SELECT e.customer_id, e.scoring_at,
           coalesce(sum(c.credit_magnitude), 0) AS posted_merchandise_credits_90d,
           max(c.posted_at) AS max_credit_line_at
    FROM eligible AS e
    LEFT JOIN prediction.posted_credit_lines AS c
      ON c.customer_id = e.customer_id
     AND c.posted_at >= e.scoring_at - interval '90 days'
     AND c.posted_at < e.scoring_at
    GROUP BY e.customer_id, e.scoring_at
)
SELECT i.customer_id, i.scoring_at,
       extract(epoch FROM (i.scoring_at - i.last_purchase_at)) / 86400 AS days_since_last_purchase,
       i.purchase_invoices_30d, i.purchase_invoices_60d, i.purchase_invoices_90d,
       i.gross_purchase_sales_30d, i.gross_purchase_sales_60d, i.gross_purchase_sales_90d,
       i.gross_purchase_sales_90d / i.purchase_invoices_90d AS average_purchase_invoice_value_90d,
       p.distinct_products_90d,
       extract(epoch FROM (i.scoring_at - i.first_observed_purchase_at)) / 86400
           AS days_since_first_observed_purchase,
       i.typical_purchase_gap_days, i.purchase_gap_observations,
       c.posted_merchandise_credits_90d,
       i.last_purchase_at, i.first_observed_purchase_at, i.max_invoice_line_at,
       p.max_product_line_at, c.max_credit_line_at
FROM invoice_features AS i
JOIN product_features AS p USING (customer_id, scoring_at)
JOIN credit_features AS c USING (customer_id, scoring_at);

CREATE UNIQUE INDEX snapshot_features_key
    ON prediction.snapshot_features (customer_id, scoring_at);
ANALYZE prediction.snapshot_features;
