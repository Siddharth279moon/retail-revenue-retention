# Phase B SQL models

Run from the project root with the local PostgreSQL instance available and the ignored `.env` configured:

```powershell
.\.venv\Scripts\python.exe src\profile_phase_b.py
.\.venv\Scripts\python.exe src\build_sql_models.py
.\.venv\Scripts\python.exe src\verify_phase_b.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

These commands ran successfully in Phase B. The profile is an evidence file, not a transformation dependency. The runner checks the active workbook SHA-256 against the source manifest and completed raw load, then applies the numbered SQL files under `sql/transformations` in one transaction. It creates or replaces only project `core` views; it does not rewrite raw data. A rerun produced the same reconciliation and duplicate-sensitivity report hashes.

| View | Grain and key | Purpose |
|---|---|---|
| `core.canonical_source` | One selected source location, `source_row_id` | Removes the verified cross-sheet overlap from analysis without changing raw rows |
| `core.non_merchandise_codes` | One exact uppercase stock code | Documents observed charges and adjustments |
| `core.classified_invoice_lines` | One canonical source row, `source_row_id` | Preserves independent flags and assigns one primary category |
| `core.invoice_summary` | One invoice number, `invoice_key` | Keeps all lines together and exposes first/last line timestamps |
| `core.product_description_reference` | Stock code and observed description, including a possible missing description | Retains description changes and their coverage |
| `core.product_dimension` | One stock code | Counts description variants without selecting an arbitrary label |
| `core.customer_country_reference` | Customer ID and observed country | Retains country changes and their coverage |
| `core.customer_dimension` | One identified customer ID | Counts country variants without selecting an arbitrary country |
| `core.calendar_dimension` | One calendar date, `calendar_date` | Provides dates over the audited coverage |
| `core.monthly_merchandise_summary` | One posting month, `month_start` | Separates merchandise purchases, credits, adjustments, unresolved, and zero-value lines |
| `core.customer_purchase_history` | Identified customer ID and eligible invoice number | Supports observed purchase history without counting invoice lines as repeat purchases |
| `core.customer_purchase_summary` | One identified customer ID | Reports first and last observed eligible purchase, distinct invoice count, and gross amount |

Invoice number is a defensible key for this workbook: there are no conflicting identified customers or countries per invoice. Eighty-three invoices have more than one line timestamp, but the maximum span is nine minutes and none crosses a calendar day. The invoice view names both timestamp endpoints. Neither a description nor a country variant is silently selected with `MIN`, `MAX`, or `DISTINCT`; the dimension views hold variant counts and separate reference views hold the actual variants. Do not use a full-history dimension attribute as a future prediction feature without reconstructing it at the historical cutoff.

The source describes `Price` in sterling. Amounts are `numeric` products of source quantity and price, with no forced two-decimal rounding. Date grouping uses the observed invoice-line timestamp without assigning a timezone. Credits are grouped by their observed posting date. See [the metric dictionary](metric_definitions.md), [classification evidence](classification_rules.md), and [reconciliation](../reports/phase_b_reconciliation.md).
