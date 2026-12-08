-- Descriptive investigation shortlist at the latest complete-month boundary.
-- It uses only purchases before the cutoff and creates no future outcome label.
WITH bounds AS (
    SELECT max(invoice_date) AS last_observed_at FROM core.canonical_source
), cutoff AS (
    SELECT CASE WHEN last_observed_at::date <
                 (date_trunc('month', last_observed_at) + interval '1 month - 1 day')::date
                THEN date_trunc('month', last_observed_at)
                ELSE date_trunc('month', last_observed_at) + interval '1 month' END AS cutoff_at
    FROM bounds
), history AS (
    SELECT h.customer_id, c.cutoff_at,
           count(*) AS historical_purchase_invoices,
           sum(h.gross_merchandise_amount) AS historical_gross_sales,
           max(h.last_line_timestamp) AS last_purchase_at,
           count(*) FILTER (WHERE h.first_line_timestamp >= c.cutoff_at - interval '90 days') AS recent_90d_invoices,
           coalesce(sum(h.gross_merchandise_amount) FILTER
             (WHERE h.first_line_timestamp >= c.cutoff_at - interval '90 days'), 0) AS recent_90d_gross_sales,
           count(*) FILTER (WHERE h.first_line_timestamp >= c.cutoff_at - interval '180 days'
                             AND h.first_line_timestamp < c.cutoff_at - interval '90 days') AS preceding_90d_invoices,
           coalesce(sum(h.gross_merchandise_amount) FILTER
             (WHERE h.first_line_timestamp >= c.cutoff_at - interval '180 days'
                AND h.first_line_timestamp < c.cutoff_at - interval '90 days'), 0) AS preceding_90d_gross_sales
    FROM core.customer_purchase_history AS h CROSS JOIN cutoff AS c
    WHERE h.first_line_timestamp < c.cutoff_at
    GROUP BY h.customer_id, c.cutoff_at
), candidates AS (
    SELECT *, (cutoff_at::date - last_purchase_at::date) AS recency_days,
           count(*) OVER () AS candidate_count
    FROM history
    WHERE historical_purchase_invoices >= 2
      AND preceding_90d_invoices >= 2
      AND recent_90d_invoices * 2 <= preceding_90d_invoices
)
SELECT customer_id, cutoff_at, candidate_count, recency_days,
       historical_purchase_invoices, historical_gross_sales,
       preceding_90d_invoices, preceding_90d_gross_sales,
       recent_90d_invoices, recent_90d_gross_sales,
       preceding_90d_invoices - recent_90d_invoices AS invoice_count_decline
FROM candidates
ORDER BY preceding_90d_gross_sales DESC, historical_gross_sales DESC, customer_id
LIMIT 50;
