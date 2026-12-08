-- Another distinct invoice must occur strictly after the first observed invoice
-- timestamp and no later than 60 elapsed days. Require complete follow-up.
WITH bounds AS (
    SELECT max(invoice_date) AS last_observed_at FROM core.canonical_source
), history AS (
    SELECT customer_id, first_line_timestamp,
           min(first_line_timestamp) OVER (PARTITION BY customer_id) AS first_purchase_at
    FROM core.customer_purchase_history
), outcomes AS (
    SELECT h.customer_id,
           date_trunc('month', h.first_purchase_at)::date AS cohort_month,
           h.first_purchase_at + interval '60 days' <= b.last_observed_at AS complete_follow_up,
           bool_or(h.first_line_timestamp > h.first_purchase_at
               AND h.first_line_timestamp <= h.first_purchase_at + interval '60 days') AS repeated_within_60_days
    FROM history AS h CROSS JOIN bounds AS b
    GROUP BY h.customer_id, h.first_purchase_at, b.last_observed_at
)
SELECT cohort_month, count(*) AS first_observed_customers,
       count(*) FILTER (WHERE complete_follow_up) AS eligible_complete_follow_up,
       count(*) FILTER (WHERE NOT complete_follow_up) AS incomplete_follow_up,
       count(*) FILTER (WHERE complete_follow_up AND repeated_within_60_days) AS repeat_customers,
       count(*) FILTER (WHERE complete_follow_up AND repeated_within_60_days)::numeric
         / nullif(count(*) FILTER (WHERE complete_follow_up), 0) AS repeat_share
FROM outcomes GROUP BY cohort_month
ORDER BY cohort_month;
