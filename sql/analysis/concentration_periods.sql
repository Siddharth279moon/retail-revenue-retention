-- A matched Jan-Nov comparison avoids the incomplete final December.
WITH periods AS (
    SELECT 'all_complete_months'::text AS period_name,
           timestamp '2009-12-01' AS start_at, timestamp '2011-12-01' AS end_at
    UNION ALL SELECT '2010_jan_nov', timestamp '2010-01-01', timestamp '2010-12-01'
    UNION ALL SELECT '2011_jan_nov', timestamp '2011-01-01', timestamp '2011-12-01'
), by_customer AS (
    SELECT p.period_name, p.start_at, p.end_at, h.customer_id,
           sum(h.gross_merchandise_amount) AS gross_sales
    FROM periods AS p
    JOIN core.customer_purchase_history AS h
      ON h.first_line_timestamp >= p.start_at AND h.first_line_timestamp < p.end_at
    GROUP BY p.period_name, p.start_at, p.end_at, h.customer_id
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY period_name ORDER BY gross_sales DESC, customer_id) AS sales_rank,
           count(*) OVER (PARTITION BY period_name) AS customer_count,
           sum(gross_sales) OVER (PARTITION BY period_name) AS identified_total
    FROM by_customer
), concentration AS (
    SELECT period_name, min(start_at) AS start_at, max(end_at) AS end_exclusive,
           max(customer_count) AS identified_customer_count,
           max(identified_total) AS identified_gross_sales,
           sum(gross_sales) FILTER (WHERE sales_rank <= 10) AS top_10_sales,
           sum(gross_sales) FILTER (WHERE sales_rank <= greatest(1, ceil(customer_count * 0.01)::bigint)) AS top_1_percent_sales,
           sum(gross_sales) FILTER (WHERE sales_rank <= greatest(1, ceil(customer_count * 0.10)::bigint)) AS top_10_percent_sales,
           max(greatest(1, ceil(customer_count * 0.01)::bigint)) AS top_1_percent_customer_count,
           max(greatest(1, ceil(customer_count * 0.10)::bigint)) AS top_10_percent_customer_count
    FROM ranked GROUP BY period_name
), all_sales AS (
    SELECT p.period_name, sum(l.signed_line_amount) AS gross_sales
    FROM periods AS p
    JOIN core.classified_invoice_lines AS l ON l.invoice_date >= p.start_at AND l.invoice_date < p.end_at
    WHERE l.primary_category = 'merchandise_purchase'
    GROUP BY p.period_name
)
SELECT c.*, a.gross_sales AS all_customer_gross_sales,
       c.identified_gross_sales / a.gross_sales AS identified_sales_coverage,
       c.top_10_sales / c.identified_gross_sales AS top_10_share,
       c.top_1_percent_sales / c.identified_gross_sales AS top_1_percent_share,
       c.top_10_percent_sales / c.identified_gross_sales AS top_10_percent_share
FROM concentration AS c JOIN all_sales AS a USING (period_name)
ORDER BY period_name;
