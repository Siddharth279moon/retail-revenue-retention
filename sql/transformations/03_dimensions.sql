-- Invoice number is unique across the canonical source. The 83 invoices whose
-- line timestamps vary are kept whole; first and last timestamps expose the span.
CREATE OR REPLACE VIEW core.invoice_summary AS
SELECT invoice AS invoice_key,
       min(invoice_date) AS first_line_timestamp,
       max(invoice_date) AS last_line_timestamp,
       count(*) AS line_count,
       count(DISTINCT customer_id) AS identified_customer_count,
       sum(signed_line_amount) AS signed_invoice_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'merchandise_purchase') AS gross_merchandise_amount,
       sum(signed_line_amount) FILTER (WHERE primary_category = 'merchandise_credit') AS merchandise_credit_signed_amount,
       count(*) FILTER (WHERE primary_category = 'merchandise_purchase') AS purchase_line_count
FROM core.classified_invoice_lines
GROUP BY invoice;

-- Preserve every description variant instead of choosing an arbitrary label.
CREATE OR REPLACE VIEW core.product_description_reference AS
SELECT stock_code, description, count(*) AS observed_line_count,
       min(invoice_date) AS first_observed_at,
       max(invoice_date) AS last_observed_at
FROM core.canonical_source
WHERE stock_code IS NOT NULL
GROUP BY stock_code, description;

CREATE OR REPLACE VIEW core.product_dimension AS
SELECT stock_code, count(*) AS description_variant_count,
       sum(observed_line_count) AS observed_line_count,
       min(first_observed_at) AS first_observed_at,
       max(last_observed_at) AS last_observed_at
FROM core.product_description_reference
GROUP BY stock_code;

-- Countries are separate observed variants. No latest country is used as a
-- historical attribute for future modelling.
CREATE OR REPLACE VIEW core.customer_country_reference AS
SELECT customer_id, country, count(*) AS observed_line_count,
       min(invoice_date) AS first_observed_at,
       max(invoice_date) AS last_observed_at
FROM core.canonical_source
WHERE customer_id IS NOT NULL
GROUP BY customer_id, country;

CREATE OR REPLACE VIEW core.customer_dimension AS
SELECT customer_id, count(*) AS country_variant_count,
       sum(observed_line_count) AS observed_line_count,
       min(first_observed_at) AS first_observed_at,
       max(last_observed_at) AS last_observed_at
FROM core.customer_country_reference
GROUP BY customer_id;

CREATE OR REPLACE VIEW core.calendar_dimension AS
SELECT day::date AS calendar_date,
       date_trunc('month', day)::date AS month_start,
       extract(year FROM day)::integer AS calendar_year,
       extract(month FROM day)::integer AS calendar_month
FROM generate_series(DATE '2009-12-01', DATE '2011-12-09', INTERVAL '1 day') AS day;
