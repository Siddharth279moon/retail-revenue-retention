-- Exact codes are mapped from observed descriptions and transaction behavior.
-- Alphanumeric codes are otherwise allowed as product references.
CREATE OR REPLACE VIEW core.non_merchandise_codes AS
SELECT code, observed_role FROM (VALUES
    ('POST', 'Postage'),
    ('DOT', 'Dotcom postage'),
    ('C2', 'Carriage'),
    ('D', 'Discount'),
    ('M', 'Manual line'),
    ('S', 'Samples'),
    ('BANK CHARGES', 'Bank charges'),
    ('AMAZONFEE', 'Amazon fee'),
    ('B', 'Bad debt adjustment'),
    ('CRUK', 'Commission'),
    ('ADJUST', 'Named adjustment'),
    ('ADJUST2', 'Named adjustment')
) AS mapping(code, observed_role);

-- The row fingerprint groups identical content. A rank greater than one is an
-- excess occurrence within the selected canonical population, not proof of an error.
CREATE OR REPLACE VIEW core.classified_invoice_lines AS
WITH ranked AS (
    SELECT c.*,
           row_number() OVER (PARTITION BY c.source_fingerprint ORDER BY c.source_row_id) AS exact_duplicate_rank
    FROM core.canonical_source AS c
), flagged AS (
    SELECT r.*, n.observed_role AS non_merchandise_role,
           upper(left(r.invoice, 1)) = 'C' AS has_cancellation_prefix,
           r.quantity < 0 AS has_negative_quantity,
           r.customer_id IS NULL AS has_missing_customer_id,
           r.exact_duplicate_rank > 1 AS is_excess_exact_duplicate,
           (r.stock_code ~* '^(gift_|TEST)') AS is_unresolved_special_code
    FROM ranked AS r
    LEFT JOIN core.non_merchandise_codes AS n ON upper(r.stock_code) = n.code
)
SELECT f.*,
       CASE
           WHEN invoice IS NULL OR stock_code IS NULL OR quantity IS NULL
             OR price IS NULL OR invoice_date IS NULL THEN 'unresolved'
           WHEN signed_line_amount = 0 THEN 'zero_value'
           WHEN non_merchandise_role IS NOT NULL THEN 'non_merchandise_adjustment'
           WHEN price < 0 OR description IS NULL OR is_unresolved_special_code
             THEN 'unresolved'
           WHEN has_cancellation_prefix AND quantity < 0 AND price > 0
             THEN 'merchandise_credit'
           WHEN NOT has_cancellation_prefix AND quantity > 0 AND price > 0
             THEN 'merchandise_purchase'
           WHEN NOT has_cancellation_prefix AND quantity < 0 AND price > 0
             THEN 'other_negative_adjustment'
           ELSE 'unresolved'
       END AS primary_category
FROM flagged AS f;
