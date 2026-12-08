# Phase B model reconciliation

The active workbook is selected by its explicit SHA-256 in the canonical SQL. Signed amounts are GBP invoice-line values using exact PostgreSQL numeric multiplication; they are not cash, profit, or accounting-recognized revenue.

| Population | Rows | Signed amount (GBP) |
|---|---:|---:|
| Raw active workbook | 1,067,371 | 19287250.568 |
| First-sheet December 2010 excluded from canonical | 22,523 | 377488.45 |
| Canonical source | 1,044,848 | 18909762.118 |

## Mutually exclusive categories

| Category | Rows | Signed amount (GBP) | Missing-ID rows |
|---|---:|---:|---:|
| merchandise_purchase | 1,015,088 | 19700954.457 | 226,882 |
| merchandise_credit | 17,974 | -719692.94 | 332 |
| other_negative_adjustment | 0 | 0 | 0 |
| non_merchandise_adjustment | 5,670 | -73389.509 | 2,041 |
| zero_value | 6,024 | 0 | 5,954 |
| unresolved | 92 | 1890.11 | 78 |

Included merchandise signed amount: 18981261.517 GBP (positive purchases plus negative merchandise credits). Excluded categories together: -71499.399 GBP. These sum to the canonical signed amount without an unexplained difference.

Eligible purchase invoices: 39,516. Average gross eligible purchase invoice value: 498.556394 GBP before presentation rounding. Active identified customers: 5,852; repeat identified customers: 4,234.

Missing-ID rows: 235,287; signed amount: 2566093.08 GBP; gross eligible merchandise sales from those rows: 2576013.46 GBP. These sales remain in the financial numerator, while identified-customer metrics exclude them.

Invoice rows: 1,044,848; monthly rows: 1,044,848 across 25 posting months. Invoice and monthly signed, gross, and credit totals equal the line totals. Product, customer, and calendar joins each preserve the canonical row count and signed amount.

Checks passed: 42. See `reports/phase_b_checks.json` for each expected and observed value.
