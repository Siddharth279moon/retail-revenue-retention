CREATE SCHEMA IF NOT EXISTS core;

-- One known workbook is selected explicitly. The first sheet's December rows
-- are retained in raw but omitted here because the second sheet contains them.
CREATE OR REPLACE VIEW core.canonical_source AS
SELECT r.source_row_id, r.workbook_sha256, r.sheet_name, r.excel_row_number,
       r.source_fingerprint, r.invoice, r.stock_code, r.description,
       r.quantity, r.invoice_date, r.price, r.customer_id, r.country,
       r.quantity * r.price AS signed_line_amount
FROM raw.invoice_lines AS r
WHERE r.workbook_sha256 = 'bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980'
  AND (
      (r.sheet_name = 'Year 2009-2010' AND r.invoice_date < TIMESTAMP '2010-12-01')
      OR
      (r.sheet_name = 'Year 2010-2011' AND r.invoice_date >= TIMESTAMP '2010-12-01')
  );
