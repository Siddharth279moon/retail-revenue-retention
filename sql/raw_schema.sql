CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.source_loads (
    workbook_sha256 text PRIMARY KEY CHECK (workbook_sha256 ~ '^[0-9a-f]{64}$'),
    workbook_name text NOT NULL,
    batch_id uuid NOT NULL UNIQUE,
    loaded_at_utc timestamptz NOT NULL DEFAULT now(),
    source_rows bigint NOT NULL CHECK (source_rows > 0),
    sheet_counts jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.invoice_lines (
    source_row_id text PRIMARY KEY CHECK (source_row_id ~ '^[0-9a-f]{64}$'),
    workbook_sha256 text NOT NULL REFERENCES raw.source_loads(workbook_sha256),
    batch_id uuid NOT NULL,
    sheet_name text NOT NULL,
    excel_row_number integer NOT NULL CHECK (excel_row_number >= 2),
    source_fingerprint text NOT NULL CHECK (source_fingerprint ~ '^[0-9a-f]{64}$'),
    loaded_at_utc timestamptz NOT NULL DEFAULT now(),
    source_values jsonb NOT NULL,
    invoice text,
    stock_code text,
    description text,
    quantity numeric,
    invoice_date timestamp without time zone,
    price numeric,
    customer_id text,
    country text,
    UNIQUE (workbook_sha256, sheet_name, excel_row_number)
);

CREATE INDEX IF NOT EXISTS invoice_lines_batch_sheet_idx
    ON raw.invoice_lines (workbook_sha256, sheet_name);
