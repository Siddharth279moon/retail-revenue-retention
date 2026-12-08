-- Posting month is the observed line timestamp month. Credits remain in their
-- recorded month and are not backdated to a presumed original sale.
CREATE OR REPLACE VIEW core.monthly_merchandise_summary AS
SELECT date_trunc('month', invoice_date)::date AS month_start,
       count(*) AS canonical_line_count,
       count(*) FILTER (WHERE customer_id IS NULL) AS missing_customer_line_count,
       sum(signed_line_amount) AS canonical_signed_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'merchandise_purchase') AS gross_merchandise_sales,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'merchandise_credit') AS merchandise_credit_signed_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'non_merchandise_adjustment') AS non_merchandise_signed_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'unresolved') AS unresolved_signed_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'other_negative_adjustment') AS other_negative_signed_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category IN ('merchandise_purchase', 'merchandise_credit')) AS net_merchandise_sales,
       count(DISTINCT invoice) FILTER (WHERE primary_category = 'merchandise_purchase') AS eligible_purchase_invoice_count,
       count(DISTINCT customer_id) FILTER (WHERE primary_category = 'merchandise_purchase') AS active_identified_customers
FROM core.classified_invoice_lines
GROUP BY date_trunc('month', invoice_date)::date;

-- One row per identified customer and eligible purchase invoice.
CREATE OR REPLACE VIEW core.customer_purchase_history AS
SELECT customer_id, invoice AS invoice_key,
       min(invoice_date) AS first_line_timestamp,
       max(invoice_date) AS last_line_timestamp,
       sum(signed_line_amount) AS gross_merchandise_amount,
       count(*) AS merchandise_line_count
FROM core.classified_invoice_lines
WHERE primary_category = 'merchandise_purchase' AND customer_id IS NOT NULL
GROUP BY customer_id, invoice;

CREATE OR REPLACE VIEW core.customer_purchase_summary AS
SELECT customer_id, count(*) AS eligible_purchase_invoice_count,
       min(first_line_timestamp) AS first_observed_eligible_purchase,
       max(last_line_timestamp) AS last_observed_eligible_purchase,
       sum(gross_merchandise_amount) AS gross_merchandise_amount
FROM core.customer_purchase_history
GROUP BY customer_id;
