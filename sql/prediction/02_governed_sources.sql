-- Narrow, indexed copies of the governed Phase B populations. No category is
-- redefined; the exact-duplicate policy stays unchanged.
DROP TABLE IF EXISTS prediction.purchase_invoices;
CREATE TABLE prediction.purchase_invoices AS
SELECT customer_id, invoice_key, first_line_timestamp, last_line_timestamp,
       gross_merchandise_amount
FROM core.customer_purchase_history;
CREATE UNIQUE INDEX purchase_invoices_key
    ON prediction.purchase_invoices (customer_id, invoice_key);
CREATE INDEX purchase_invoices_customer_time
    ON prediction.purchase_invoices (customer_id, first_line_timestamp);
CREATE INDEX purchase_invoices_time
    ON prediction.purchase_invoices (first_line_timestamp);

DROP TABLE IF EXISTS prediction.purchase_product_lines;
CREATE TABLE prediction.purchase_product_lines AS
SELECT customer_id, invoice_date AS posted_at, stock_code
FROM core.classified_invoice_lines
WHERE primary_category = 'merchandise_purchase' AND customer_id IS NOT NULL;
CREATE INDEX purchase_products_customer_time
    ON prediction.purchase_product_lines (customer_id, posted_at);

DROP TABLE IF EXISTS prediction.posted_credit_lines;
CREATE TABLE prediction.posted_credit_lines AS
SELECT customer_id, invoice_date AS posted_at,
       -signed_line_amount AS credit_magnitude
FROM core.classified_invoice_lines
WHERE primary_category = 'merchandise_credit' AND customer_id IS NOT NULL;
CREATE INDEX posted_credits_customer_time
    ON prediction.posted_credit_lines (customer_id, posted_at);

ANALYZE prediction.purchase_invoices;
ANALYZE prediction.purchase_product_lines;
ANALYZE prediction.posted_credit_lines;
