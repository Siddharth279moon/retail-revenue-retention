# Lossless raw loading

The project uses an isolated PostgreSQL 18.7 instance under `.local/` on this machine. Its archive came from the [EDB binary distribution linked by PostgreSQL](https://www.postgresql.org/download/windows/) and matched EDB's published SHA-256 checksum. The cluster uses password authentication from initialization, binds to `127.0.0.1`, and has a dedicated `retail_revenue` database owned by a non-superuser project login. `.local/` and `.env` are ignored by Git. No password belongs in this document or a command line.

The local port is recorded in `.env`. A clean installation may choose another available port. The project setup helper is `src/setup_local_postgres.py`; do not run it over an existing `.env` or cluster. On this machine the sandbox blocked launching the server process, so the existing cluster was started through an approved local command. For another checkout, use its own PostgreSQL installation, cluster path, and port from its local configuration. Do not start another cluster on a port already in use. The [reproduction guide](reproduction_guide.md) uses a standard installation and does not depend on this machine's `.local/` binary path or port.

From the project root, with the instance available:

```powershell
.\.venv\Scripts\python.exe src\test_load_recovery.py
.\.venv\Scripts\python.exe src\load_raw.py
.\.venv\Scripts\python.exe src\verify_raw.py
.\.venv\Scripts\python.exe src\load_raw.py
```

The first command induces a failure after ten rows in the isolated `raw_test` schema and checks that no test rows or completed test manifest survive. The normal loader verifies the workbook against `docs/source_manifest.json` and `reports/audit_summary.json`, then streams all rows through PostgreSQL `COPY` inside one transaction. The verification command compares the database with the audited counts. The last command should report a verified existing load with no inserts.

`sql/raw_schema.sql` defines a source-load manifest and `raw.invoice_lines`. Its primary key is a hash of workbook SHA-256, sheet, Excel row number, and a full-row fingerprint. A separate unique constraint protects the source location. Identical transaction content at different source positions therefore remains as separate rows. The workbook checksum distinguishes changed source versions; a normal rerun does not replace a completed batch. A failed transaction leaves neither a completed manifest nor partial raw rows.

The table retains the original eight cell values as typed JSON in source column order: `Invoice`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `Price`, `Customer ID`, and `Country`. Each JSON entry records the Python value type and a string value, with source blanks as JSON null. Searchable columns retain identifiers as text, missing IDs as SQL NULL, quantities and prices as unbounded PostgreSQL `numeric`, and invoice timestamps as `timestamp without time zone`. The workbook has no confirmed timezone. No prices are rounded to two decimals. The JSON representation records values returned by the XLSX reader, not cell formatting or the internal XML bytes; the untouched workbook remains the ultimate source.

The loader does not remove duplicate rows, overlap, cancellations, negative amounts, special stock codes, or missing customer IDs. The [overlap diagnostic](../reports/december_2010_overlap.md) proposes a rule for a later canonical view, without applying it to raw storage.
