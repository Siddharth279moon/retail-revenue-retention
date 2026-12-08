-- One row per canonical posting month. The final observed month is partial;
-- December 2010 is interior and uses the second sheet's full source segment.
WITH coverage AS (
    SELECT min(invoice_date) AS first_observed_at,
           max(invoice_date) AS last_observed_at
    FROM core.canonical_source
), identified_purchases AS (
    SELECT date_trunc('month', first_line_timestamp)::date AS month_start,
           count(DISTINCT customer_id) AS active_identified_customers,
           count(*) AS identified_purchase_invoices,
           sum(gross_merchandise_amount) AS identified_gross_sales
    FROM core.customer_purchase_history
    GROUP BY 1
), monthly AS (
    SELECT m.month_start, m.canonical_line_count,
           coalesce(m.gross_merchandise_sales, 0) AS gross_sales,
           -coalesce(m.merchandise_credit_signed_amount, 0) AS credit_magnitude,
           coalesce(m.net_merchandise_sales, 0) AS net_sales,
           m.eligible_purchase_invoice_count AS purchase_invoices,
           coalesce(p.active_identified_customers, 0) AS active_identified_customers,
           coalesce(p.identified_purchase_invoices, 0) AS identified_purchase_invoices,
           coalesce(p.identified_gross_sales, 0) AS identified_gross_sales,
           coalesce(m.gross_merchandise_sales, 0) - coalesce(p.identified_gross_sales, 0) AS unidentified_gross_sales,
           CASE WHEN m.month_start = date_trunc('month', c.first_observed_at)::date
                     AND c.first_observed_at::date > m.month_start THEN false
                WHEN m.month_start = date_trunc('month', c.last_observed_at)::date
                     AND c.last_observed_at::date < (m.month_start + interval '1 month - 1 day')::date THEN false
                ELSE true END AS complete_month
    FROM core.monthly_merchandise_summary AS m
    CROSS JOIN coverage AS c
    LEFT JOIN identified_purchases AS p USING (month_start)
), compared AS (
    SELECT m.*,
           lag(gross_sales) OVER (ORDER BY month_start) AS prior_gross,
           lag(net_sales) OVER (ORDER BY month_start) AS prior_net,
           lag(complete_month) OVER (ORDER BY month_start) AS prior_complete,
           lag(gross_sales, 12) OVER (ORDER BY month_start) AS year_ago_gross,
           lag(net_sales, 12) OVER (ORDER BY month_start) AS year_ago_net,
           lag(complete_month, 12) OVER (ORDER BY month_start) AS year_ago_complete
    FROM monthly AS m
)
SELECT month_start, complete_month, canonical_line_count,
       gross_sales, credit_magnitude, net_sales,
       purchase_invoices, gross_sales / nullif(purchase_invoices, 0) AS average_purchase_invoice_value,
       active_identified_customers, identified_purchase_invoices,
       identified_gross_sales, unidentified_gross_sales,
       identified_gross_sales / nullif(gross_sales, 0) AS identified_sales_share,
       identified_purchase_invoices::numeric / nullif(active_identified_customers, 0) AS invoices_per_active_identified_customer,
       identified_gross_sales / nullif(identified_purchase_invoices, 0) AS average_identified_purchase_invoice_value,
       credit_magnitude / nullif(gross_sales, 0) AS same_month_credit_to_gross_ratio,
       CASE WHEN complete_month AND prior_complete THEN gross_sales / nullif(prior_gross, 0) - 1 END AS gross_mom_change,
       CASE WHEN complete_month AND prior_complete THEN net_sales / nullif(prior_net, 0) - 1 END AS net_mom_change,
       CASE WHEN complete_month AND year_ago_complete THEN gross_sales / nullif(year_ago_gross, 0) - 1 END AS gross_yoy_change,
       CASE WHEN complete_month AND year_ago_complete THEN net_sales / nullif(year_ago_net, 0) - 1 END AS net_yoy_change
FROM compared
ORDER BY month_start;
