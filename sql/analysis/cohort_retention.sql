-- Monthly purchase activity can disappear and return. This is not a survival
-- curve. Complete months with no returning buyers are explicit zeroes.
WITH bounds AS (
    SELECT date_trunc('month', min(invoice_date))::date AS first_month,
           date_trunc('month', max(invoice_date))::date AS last_month,
           max(invoice_date)::date AS last_date
    FROM core.canonical_source
), members AS (
    SELECT customer_id,
           date_trunc('month', first_observed_eligible_purchase)::date AS cohort_month
    FROM core.customer_purchase_summary
), cohort_sizes AS (
    SELECT cohort_month, count(*) AS cohort_size
    FROM members GROUP BY cohort_month
), customer_activity AS (
    SELECT DISTINCT customer_id,
           date_trunc('month', first_line_timestamp)::date AS activity_month
    FROM core.customer_purchase_history
), active_counts AS (
    SELECT m.cohort_month, a.activity_month, count(*) AS active_customers
    FROM members AS m
    JOIN customer_activity AS a USING (customer_id)
    GROUP BY m.cohort_month, a.activity_month
), grid AS (
    SELECT c.cohort_month, c.cohort_size, age.month_index,
           (c.cohort_month + age.month_index * interval '1 month')::date AS activity_month,
           b.first_month, b.last_month, b.last_date
    FROM cohort_sizes AS c CROSS JOIN generate_series(0, 24) AS age(month_index)
    CROSS JOIN bounds AS b
), status AS (
    SELECT g.*, coalesce(r.active_customers, 0) AS observed_active_customers,
           CASE WHEN g.activity_month > g.last_month THEN 'future'
                WHEN g.activity_month = g.last_month
                     AND g.last_date < (g.last_month + interval '1 month - 1 day')::date THEN 'partial_month'
                ELSE 'complete' END AS observation_status
    FROM grid AS g
    LEFT JOIN active_counts AS r ON r.cohort_month = g.cohort_month AND r.activity_month = g.activity_month
)
SELECT cohort_month, cohort_size, month_index, activity_month,
       CASE WHEN cohort_month = first_month THEN 'earliest_cohort_left_censored'
            WHEN cohort_month = last_month AND last_date < (last_month + interval '1 month - 1 day')::date
                 THEN 'partial_acquisition_month'
            ELSE 'complete_acquisition_month' END AS cohort_note,
       observation_status,
       CASE WHEN observation_status = 'complete' THEN observed_active_customers END AS active_customers,
       CASE WHEN observation_status = 'complete' THEN observed_active_customers::numeric / cohort_size END AS retention_rate
FROM status
ORDER BY cohort_month, month_index;
