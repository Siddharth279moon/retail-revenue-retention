-- January-November is fully observed in both 2010 and 2011. The customer
-- identity uses the same identified purchases in each numerator and factor.
WITH periods AS (
    SELECT make_date(year, 1, 1)::timestamp AS start_at,
           make_date(year, 12, 1)::timestamp AS end_at,
           year
    FROM (VALUES (2010), (2011)) AS years(year)
), sales AS (
    SELECT p.year,
           sum(l.signed_line_amount) FILTER (WHERE l.primary_category = 'merchandise_purchase') AS gross_sales,
           -sum(l.signed_line_amount) FILTER (WHERE l.primary_category = 'merchandise_credit') AS credit_magnitude,
           sum(l.signed_line_amount) FILTER (WHERE l.primary_category = 'merchandise_purchase' AND l.customer_id IS NULL) AS unidentified_gross_sales
    FROM periods AS p
    JOIN core.classified_invoice_lines AS l ON l.invoice_date >= p.start_at AND l.invoice_date < p.end_at
    GROUP BY p.year
), customer_factors AS (
    SELECT p.year, count(DISTINCT h.customer_id) AS active_identified_customers,
           count(*) AS identified_purchase_invoices,
           sum(h.gross_merchandise_amount) AS identified_gross_sales
    FROM periods AS p
    JOIN core.customer_purchase_history AS h ON h.first_line_timestamp >= p.start_at AND h.first_line_timestamp < p.end_at
    GROUP BY p.year
)
SELECT s.year, DATE '2010-01-01' + (s.year - 2010) * interval '1 year' AS start_at,
       DATE '2010-12-01' + (s.year - 2010) * interval '1 year' AS end_exclusive,
       s.gross_sales, s.credit_magnitude, s.gross_sales - s.credit_magnitude AS net_sales,
       f.identified_gross_sales, s.unidentified_gross_sales,
       f.active_identified_customers, f.identified_purchase_invoices,
       f.identified_purchase_invoices::numeric / f.active_identified_customers AS invoices_per_active_customer,
       f.identified_gross_sales / f.identified_purchase_invoices AS average_identified_invoice_value,
       s.credit_magnitude / s.gross_sales AS credit_to_gross_ratio
FROM sales AS s JOIN customer_factors AS f USING (year)
ORDER BY year;
