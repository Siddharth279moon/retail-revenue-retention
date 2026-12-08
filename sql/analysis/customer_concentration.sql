-- Monthly ranking uses identified-customer gross merchandise purchase value.
-- Top percentage counts are CEIL(population * percentage), with a minimum of 1.
WITH cutoff AS (
    SELECT CASE WHEN max(invoice_date)::date <
                 (date_trunc('month', max(invoice_date)) + interval '1 month - 1 day')::date
                THEN date_trunc('month', max(invoice_date))
                ELSE date_trunc('month', max(invoice_date)) + interval '1 month' END AS end_exclusive
    FROM core.canonical_source
), by_customer AS (
    SELECT date_trunc('month', first_line_timestamp)::date AS month_start,
           customer_id, sum(gross_merchandise_amount) AS gross_sales
    FROM core.customer_purchase_history
    WHERE first_line_timestamp < (SELECT end_exclusive FROM cutoff)
    GROUP BY 1, customer_id
), ranked AS (
    SELECT *, row_number() OVER (PARTITION BY month_start ORDER BY gross_sales DESC, customer_id) AS sales_rank,
           count(*) OVER (PARTITION BY month_start) AS customer_count,
           sum(gross_sales) OVER (PARTITION BY month_start) AS identified_total
    FROM by_customer
), concentration AS (
    SELECT month_start, max(customer_count) AS identified_customer_count,
           max(identified_total) AS identified_gross_sales,
           sum(gross_sales) FILTER (WHERE sales_rank <= 10) AS top_10_sales,
           sum(gross_sales) FILTER (WHERE sales_rank <= greatest(1, ceil(customer_count * 0.01)::bigint)) AS top_1_percent_sales,
           sum(gross_sales) FILTER (WHERE sales_rank <= greatest(1, ceil(customer_count * 0.10)::bigint)) AS top_10_percent_sales,
           max(greatest(1, ceil(customer_count * 0.01)::bigint)) AS top_1_percent_customer_count,
           max(greatest(1, ceil(customer_count * 0.10)::bigint)) AS top_10_percent_customer_count
    FROM ranked GROUP BY month_start
)
SELECT c.*, m.gross_merchandise_sales AS all_customer_gross_sales,
       c.identified_gross_sales / m.gross_merchandise_sales AS identified_sales_coverage,
       c.top_10_sales / c.identified_gross_sales AS top_10_share,
       c.top_1_percent_sales / c.identified_gross_sales AS top_1_percent_share,
       c.top_10_percent_sales / c.identified_gross_sales AS top_10_percent_share
FROM concentration AS c
JOIN core.monthly_merchandise_summary AS m USING (month_start)
ORDER BY month_start;
