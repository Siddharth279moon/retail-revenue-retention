# Phase F dashboard export dictionary

The [export script](../src/export_dashboard.py) reads the existing governed Phase C SQL results from the local PostgreSQL database and checks them against their saved Phase C CSVs. It reads only the preserved Phase E2 selected-model predictions and Phase D pre-scoring features for the account list. It does not train, recalibrate, or rescore a model. Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -u src\export_dashboard.py --output-dir data/processed/dashboard
```

`--output-dir` may name the default or a nested folder under this project's ignored `data/processed/dashboard/`; it cannot write into the frozen Phase D or E2 directories. The script writes UTF-8 CSVs and `export_manifest.json` there. Its hashes, SQL fingerprints, E2 manifest hash, table counts, and UTC export time do not contain database credentials. The small [reconciliation result](../reports/phase_f_reconciliation.json) is stored under `reports/`. All tables below refresh together with the command above, followed by **Refresh** in Power BI Desktop. Source invoice timestamps have no assumed timezone; `exported_at_utc` is the export process time.

| CSV table | Grain and key | Source and date meaning | Rows in current export |
|---|---|---|---:|
| `dim_month` | One posting month; `month_start` | `monthly_performance.sql`; `complete_month` flags the source observation span. December 2010 is complete; December 2011 is partial. | 25 |
| `monthly_sales` | One posting month; `month_start` | `monthly_performance.sql` over Phase B views. Purchase sales, credit magnitude, net sales, and purchase invoice count use posting month. Credit posting does not imply original purchase month. | 25 |
| `sales_coverage` | One posting month and ID status; `(month_start, id_status)` | `monthly_performance.sql`. Identified and unidentified gross eligible purchase values sum to total monthly gross. The ID status describes purchase records, not a customer dimension. | 50 |
| `customer_concentration` | One complete posting month; `month_start` | `customer_concentration.sql`. Identified customers are ranked by gross purchase value within that month; unidentified sales are excluded from the ranking denominator. The partial final month is excluded. | 24 |
| `cohort_sizes` | One first-observed-purchase cohort; `cohort_month` | `cohort_retention.sql`. `cohort_size` is the original identified cohort denominator; `cohort_note` marks left-censored or partial acquisition observation. First observed does not establish true acquisition. | 25 |
| `cohort_retention` | One cohort and elapsed calendar-month index; `(cohort_month, month_index)` | `cohort_retention.sql`. `activity_month` is the observed purchase month. Future and partial activity cells have blank counts and rates; a complete month without activity is zero. | 625 |
| `cohort_repeat_60d` | One first-observed-purchase cohort; `cohort_month` | `repeat_within_60_days.sql`. Only customers with complete individual 60-day follow-up enter the repeat-share denominator. This descriptive measure differs from the snapshot model label. | 25 |
| `review_accounts` | One identified customer at one historical scoring month; `(scoring_month, customer_id)` | Preserved E2 selected-model predictions joined by key to the Phase D export. The date is the first-of-month cutoff in August, September, or October 2011. Recency, counts, purchase value, and credits are strictly pre-scoring; no future outcome or label is exported. Rank uses descending inactivity probability then customer ID ascending. | 6,083 |
| `review_capacity` | One tested capacity option; `capacity_label` | Fixed 10% and 20% monthly budgets from E1/E2. It is a disconnected report selector, not an observed staffing limit. | 2 |
| `evaluation_review` | One scoring month, method, and capacity; `(scoring_month, method, capacity_label)` | Preserved E2 monthly metrics for selected full logistic and recency rule at 10% and 20%. The scoring date identifies a historical snapshot; outcomes were observed over the following 60 days. | 12 |
| `evaluation_probability` | One probability-producing method; `method` | Preserved E2 pooled three-month Brier score, log loss, mean predicted repeat rate, and observed repeat rate. Recency rule is omitted because it supplies no probability. | 3 |
| `evaluation_interval` | One frozen full-test comparison; `scope` | Preserved E2 selected-minus-recency 10% equal-month difference and customer-cluster percentile limits. Applies only to all three test months, with fitted models fixed. | 1 |
| `dashboard_refresh` | One export event; no analytical key | UTC export timestamp from the script, for an on-report refresh note. | 1 |

`gross_sales`, `credit_magnitude`, `net_sales`, and pre-scoring purchase values are sterling invoice-line amounts. Credits are exported as a **positive magnitude**; net merchandise sales equals gross minus credit magnitude. They are not cash collected, accounting profit, or actual customer lifetime value. The canonical source retains original duplicate occurrences under the documented Phase B policy. Missing-ID eligible purchases remain in sales totals and coverage, but cannot enter customer cohorts or the review list.

## Recommended model relationships

The PBIP defines these five active, single-direction business relationships:

1. `dim_month[month_start]` (one) → `monthly_sales[month_start]` (many).
2. `dim_month[month_start]` (one) → `sales_coverage[month_start]` (many).
3. `dim_month[month_start]` (one) → `customer_concentration[month_start]` (many).
4. `cohort_sizes[cohort_month]` (one) → `cohort_retention[cohort_month]` (many).
5. `cohort_sizes[cohort_month]` (one) → `cohort_repeat_60d[cohort_month]` (one).

Leave `review_accounts`, `review_capacity`, `evaluation_review`, `evaluation_probability`, `evaluation_interval`, and `dashboard_refresh` disconnected from the business-model relationships. Power BI Desktop currently also generated five private auto-date helper relationships for date columns; these point only to their own local date tables and are not used by dashboard visuals. They do not connect sales to customer snapshots. Do not create fact-to-fact relationships, join snapshots to transaction facts, or sum repeated `cohort_size` values from the 625-cell retention table. The [DAX measures](../dashboard/measures.dax) sum sales only from `monthly_sales`, use a separate coverage fact, and take cohort sizes from `cohort_sizes`. This prevents repeated snapshots or cohort cells from multiplying sales and denominators.

## Field rules for report assembly

- The page-one month slicer and trend axes use `dim_month[month_start]`. Set a page-level `dim_month[complete_month] = true` filter. The gross, credit, net, coverage, and concentration measures also enforce complete months. Do not mark December 2010 partial.
- The cohort heatmap uses `cohort_sizes[cohort_month]` for rows, `cohort_retention[month_index]` for columns, and `Cohort Retention` for values. Format values as percentages. Leave future/partial cells blank; do not replace null with zero.
- The account-review month slicer uses `review_accounts[scoring_month]` with single selection required. The disconnected `review_capacity[capacity_label]` slicer is single-select 10% or 20%. Filter the account table visual to `[Review List Flag] = 1` and sort by `review_rank` ascending. Show estimated inactivity probability as an estimate and omit future labels.
- The evaluation page filters `evaluation_review[capacity_label] = 10%`. Use `evaluation_review[scoring_month]` for the month slicer and chart axis. The interval and pooled probability measures blank when fewer than all three test months are selected. Show equal-month and pooled precision with distinct labels; their denominators differ.
