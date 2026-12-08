# Phase D point-in-time feature dictionary

Each row describes one identified customer at a first-of-month scoring timestamp
`t` at 00:00. Eligibility requires an eligible merchandise purchase invoice
whose first line timestamp is in `[t − 90 days, t)`. The source timestamp has no
assumed timezone. Features are computed from governed Phase B purchase invoices,
purchase lines, and supported merchandise credits posted strictly before `t`.
The source's exact duplicate occurrences remain included under the Phase B
policy. `customer_id` and `scoring_at` are keys, not predictors.

| Feature | Formula and source | Lookback, units, NULL meaning |
|---|---|---|
| `days_since_last_purchase` | `(t − latest eligible purchase invoice timestamp) / 86400 seconds`; `prediction.purchase_invoices` from `core.customer_purchase_history` | All observed pre-`t` history; fractional days; never NULL for eligible rows |
| `purchase_invoices_30d`, `_60d`, `_90d` | Distinct eligible purchase invoice rows with first line timestamp in `[t − N days, t)` | 30, 60, 90 elapsed days; integer counts; zero is observed absence; 90-day count is at least one by eligibility |
| `gross_purchase_sales_30d`, `_60d`, `_90d` | Sum of governed positive merchandise purchase invoice amounts in the corresponding interval | 30, 60, 90 elapsed days; GBP numeric at full SQL precision; zero means no eligible purchase in window |
| `average_purchase_invoice_value_90d` | `gross_purchase_sales_90d / purchase_invoices_90d` | 90 days; GBP per invoice, full SQL numeric precision; denominator is nonzero for eligible rows |
| `distinct_products_90d` | Count of distinct `stock_code` on governed eligible purchase lines posted in `[t − 90 days, t)`; `prediction.purchase_product_lines` | 90 days; integer count; zero means no qualifying product line, which would warrant investigation for an eligible snapshot |
| `days_since_first_observed_purchase` | `(t − earliest observed pre-`t` eligible purchase invoice timestamp) / 86400 seconds` | All observed pre-`t` history; fractional days; this is observed tenure, not actual customer age; never NULL for eligible rows |
| `typical_purchase_gap_days` | Arithmetic mean elapsed days between consecutive observed eligible purchase invoice timestamps before `t`, ordered by timestamp then invoice key | All observed pre-`t` history; fractional days; NULL means fewer than two observed invoices, never zero-filled |
| `purchase_gap_observations` | Number of consecutive invoice gaps contributing to the mean | All observed pre-`t` history; integer; zero explicitly accompanies NULL mean |
| `posted_merchandise_credits_90d` | Positive magnitude of identified-customer `merchandise_credit` lines posted in `[t − 90 days, t)` | 90 days; GBP numeric; zero means no supported posted credits. Credits are not linked to original purchase dates or subtracted from gross features |

The purchase invoice table has one row per customer and invoice. Product and
credit features are aggregated separately before joining to snapshot keys, so
line-level joins cannot inflate invoice counts or purchase value. Audit-only
timestamps (`last_purchase_at`, `first_observed_purchase_at`,
`max_invoice_line_at`, `max_product_line_at`, `max_credit_line_at`) remain in the
feature table to verify availability and are omitted from the model export.

## Outcome and controlled export

`repeat_purchase_60d` is 1 if at least one eligible merchandise purchase
invoice has a first line timestamp in `[t, t + 60 days)`; otherwise it is 0.
The outcome table also retains the first qualifying purchase timestamp and
invoice count for audit. Credit-only activity never qualifies. Every exported
row requires the final observed canonical timestamp to reach at least
`t + 60 days`. The controlled export joins feature, outcome, and split rows on
`(customer_id, scoring_at)` and lives in ignored `data/processed/`.

SQL keeps purchase and credit amounts as exact `numeric`. A later ML phase may
convert them to floating point or scale them inside a train-fitted preprocessing
pipeline; that conversion is not part of Phase D. No feature is chosen using
outcome associations here.
