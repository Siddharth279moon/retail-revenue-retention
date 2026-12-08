# Phase F export reconciliation

**Status:** The local dashboard CSV export completed; **no Power BI report has been rendered or inspected**. The machine-readable [check report](phase_f_reconciliation.json) records **34 passed, 0 failed**. The ignored local [export manifest](../data/processed/dashboard/export_manifest.json) records 13 CSV row counts, SQL and E2 fingerprints, file hashes, and the UTC run time. No credentials are exported.

The exporter reran four governed Phase C SQL queries against the project PostgreSQL database and required their full row results to equal the previously saved Phase C CSVs. It also required the Phase D export, Phase E2 predictions, comparison files, result JSON, and E2 configuration to match the preserved initial E2 manifest. It did not fit, score, or change a model.

| Reconciliation | Export result | Interpretation |
|---|---:|---|
| Canonical gross merchandise purchases, all observed months | £19,700,954.457 | £19,700,954.46 when displayed to pennies |
| Positive posted merchandise credit magnitude, all months | £719,692.94 | Credits subtract from net; posting month need not be purchase month |
| Net merchandise sales, all months | £18,981,261.517 | Gross minus credit magnitude; £18,981,261.52 displayed |
| Identified gross purchases, all months | £17,124,940.997 | Customer-level analysis is limited to identified purchases |
| Unidentified gross purchases, all months | £2,576,013.460 | Retained in sales totals; identified plus unidentified equals gross |
| Complete-month gross / credits / net | £19,085,461.187 / £545,566.18 / £18,539,895.007 | 24 full months; partial December 2011 excluded, complete December 2010 included |
| Complete-follow-up first-purchase repeat | 2,064 / 5,492 = 37.58% | Distinct descriptive cohort measure, not the snapshot target |
| Frozen historical review account rows | 6,083 | Unique customer and scoring-month keys; future outcome omitted |

Each month's exported gross equals identified plus unidentified gross exactly at source decimal precision, and gross less positive credit magnitude equals net. Cohort activity counts never exceed their original denominators. Future and partial cohort activity cells remain blank. The exporter re-sorted preserved inactivity scores by descending score then customer ID ascending, checked the 10% and 20% monthly floor budgets, and verified captured inactive counts against preserved E2 results without exporting individual outcomes.

| Scoring month | Eligible | 10% slots | Selected inactive captured | Recency inactive captured | 20% slots |
|---|---:|---:|---:|---:|---:|
| Aug 2011 | 2,019 | 201 | 168 | 128 | 403 |
| Sep 2011 | 1,919 | 191 | 138 | 103 | 383 |
| Oct 2011 | 2,145 | 214 | 160 | 118 | 429 |

The exported unrounded monthly evaluation rows reproduce **76.87%** selected and **57.58%** recency equal-month top-10% precision, a **+19.28 percentage-point** difference. The separately weighted pooled values are **76.90%** and **57.59%** over 606 review slots. The preserved exploratory full-test interval is **+14.13 to +24.23 points**. Its dashboard measure must disappear for a filtered month subset.

These are **data-export and arithmetic checks**, not rendered-report checks. Power BI imports, relationships, visual filters, slicer interactions, formatting, and screenshots remain unverified until Desktop is installed and the four-page report is built. The [assembly guide](../dashboard/README.md) lists that gate. Invoice values do not measure cash, accounting profit, or actual customer lifetime value; model ranking does not prove outreach impact.
