# Phase F Power BI Desktop assembly

**Status: a local Desktop-created PBIP exists with four named pages, 13 imported tables, 40 measures, and 56 PBIR visual definitions.** The project owner reports manually checking the report pages and interactions on 2026-12-08. The assistant did not inspect their final rendering because desktop control failed; see the [visual-verification record](../reports/phase_f_visual_verification.md). No dashboard screenshots exist. The owner confirmation is recorded separately from the 34 export and 25 report-source checks. No sign-in, trial, paid plan, or cloud publishing is needed to inspect the PBIP locally.

Open the actual [PBIP project](Retail%20Revenue%20%26%20Retention%20Intelligence.pbip) in Power BI Desktop. The [data dictionary](../docs/dashboard_data_dictionary.md) gives every table's grain, key, source, date meaning, and refresh command. The checked-in [Power Query files](power_query/), [DAX measures](measures.dax), [semantic-model builder](../src/build_powerbi_semantic_model.py), and [PBIR page builder](../src/build_powerbi_report.py) are the reproducible report sources. The row-level exports live under ignored `data/processed/dashboard/`. The [export reconciliation](../reports/phase_f_reconciliation.json) has 34 passing checks; the [report-source validation](../reports/phase_f_report_validation.json) has 25 passing checks. Neither validation replaces visual inspection. No credentials are written to CSVs or report source files.

## Import and model

1. With the project PostgreSQL cluster running, refresh exports from the repository root:

   ```powershell
   .\.venv\Scripts\python.exe -u src\export_dashboard.py --output-dir data/processed/dashboard
   ```

2. Open the PBIP file above. `ExportFolder` is a Power Query text parameter currently set to `C:\Projects\retail_revenue\data\processed\dashboard`. If you use a nested export folder, change that parameter through **Transform data → Manage Parameters**. The imported queries call the shared `ImportCsv` function, preserve customer IDs as text, and leave incomplete retention cells null.
3. Select **Refresh**, wait for all 13 tables to load, then **Save**. On a clean checkout the ignored `.pbi/cache.abf` is absent, so this first refresh is required. Compare row counts with `data/processed/dashboard/export_manifest.json`. Power BI may create private auto-date helper tables and relationships; the five governed relationships in the [data dictionary](../docs/dashboard_data_dictionary.md) are the business-model links. Do not link transaction facts to repeated customer snapshots.
4. The 40 measures are already in the PBIP semantic model. GBP values are formatted as currency, shares as percentages, counts as whole numbers, and point differences as decimal values. The source [DAX file](measures.dax) records their expressions. The PBIR pages are already authored. Do not publish.

Power BI imports local CSVs; the Python exporter is the only component that reads ignored `.env` for PostgreSQL. For each refresh, rerun the exporter, then select **Refresh** in Desktop. The `dashboard_refresh` query supplies a UTC export timestamp. If the export folder changes, update only `ExportFolder`. If rebuilding source definitions, save and close Desktop first, run the relevant build script, reopen the PBIP, refresh, and inspect it again. Microsoft documents PBIP TMDL and PBIR as editable project formats.

## Page 1 — Sales overview

The authored page filters `dim_month[complete_month]` to true, excluding partial December 2011 while retaining complete December 2010. Five cards show gross merchandise sales, positive posted credit magnitude, net merchandise sales, purchase invoice count, and average purchase invoice value. The DAX average divides total gross by total invoices. Three line charts show monthly sales and credits, identified versus unidentified gross purchases, and monthly identified-customer concentration. An identified-sales coverage card and source-policy note complete the page. Check the rendered values, date axis, and chart labels in Desktop.

## Page 2 — Customer retention

The authored matrix uses `cohort_sizes[cohort_month]` as rows, `cohort_retention[month_index]` as columns, and `Cohort Retention` as the percentage value. Its blue cell gradient leaves null cells uncolored. Future and partial cells must stay blank; zero represents a complete month without an observed purchase. Original cohort size comes from `cohort_sizes`, never the repeated retention rows. The page also has a cohort slicer, an elapsed-month retention line, and 60-day complete-follow-up cards. The full-history repeat reference is 2,064 / 5,492 = 37.58%. First observed purchase does not prove acquisition; customers can skip a month and return. Check the heatmap and blank cells in Desktop.

## Page 3 — Historical account review

Title this page **Historical account review — Aug–Oct 2011**. Use required single-select `review_accounts[scoring_month]` and disconnected single-select `review_capacity[capacity_label]` slicers, defaulting to 10%. Show `Eligible Review Accounts`, `Review Slots`, and `Refresh Timestamp UTC` cards. At 10% the monthly eligible/slot pairs are 2,019/201, 1,919/191, and 2,145/214. At 20% the slot counts are 403, 383, and 429.

The authored account table contains `review_rank`, `customer_id`, `inactivity_probability`, `days_since_last_purchase`, `purchase_invoices_30d`, `purchase_invoices_90d`, `gross_purchase_sales_90d`, and `posted_merchandise_credits_90d`. Its visual-level `[Review List Flag]` filter and ascending rank sort are in PBIR. The probability and 90-day value headings identify estimates and prior purchases. Scores and attributes are frozen before scoring; no future purchase outcomes or evaluation labels are on this page. Check that the list stops at the selected slot count in Desktop.

## Page 4 — Historical model evaluation

The authored page filters `evaluation_review[capacity_label]` to 10%. Its evaluation-month slicer is independent of page 3. A monthly line chart plots `Monthly Review Precision` by method, and a month/method table shows review slots, inactive cases captured, precision, and background inactivity prevalence. The method codes in the export are `full_logistic_c0.1` and `recency_rule`; use the frozen model card to interpret them. Check method labels and chart interactions in Desktop.

Distinct authored cards show selected and recency **equal-month** precision, their unrounded difference in percentage points, and separately labeled **pooled** precision. For the full three-month 10% view they must show 76.87%, 57.58%, +19.28 pp, 76.90%, and 57.59%. Conditional interval cards must show +14.13 to +24.23 pp only when all three months are in scope; they blank for subsets. The interval is exploratory and conditional on the fitted models and three observed months. Verify these interactions in Desktop, including chart selections.

The page has selected-model Brier score, log loss, mean predicted repeat rate, and observed repeat rate cards: 0.2044, 0.5929, 51.61%, and 55.52% for the full test. These cards blank on month subsets. The [calibration figure](../reports/figures/phase_e2_calibration.png) remains a separate static report asset and is not embedded in this page. This is a historical model check, not prospective validation or evidence that outreach improves retention. The page note describes repeated snapshots, missing IDs, retained duplicates, and variable wholesale cadence.

## Rendered-report verification

Close any open Desktop copy, then reopen the PBIP to load the latest PBIR source. Select **Refresh** if prompted, and inspect every page. The complete-month sales cards should use gross £19,085,461.19, positive credit magnitude £545,566.18, net £18,539,895.01, and 38,700 purchase invoices. The all-source values, which include partial December 2011, are £19,700,954.46 / £719,692.94 / £18,981,261.52. The complete-month identified and unidentified gross values are £16,611,710.57 and £2,473,750.62. Check signs, December 2010 inclusion, and December 2011 exclusion on both cards and charts. Confirm the sales page does not change when a historical review selector moves.

On retention, confirm the matrix has cohort rows, elapsed-month columns, and blank future/partial cells, with original sizes taken from `cohort_sizes`. The complete-follow-up summary is 2,064 repeat purchasers of 5,492 eligible customers (37.58%). On review, check that month and capacity selectors are single-select and default to August 2011 and 10%; monthly 10% slots are 201, 191, 214 and 20% slots are 403, 383, 429. The list must stop at the selected slot count and sort by rank. No future outcome may appear there.

On evaluation, confirm the default three-month 10% cards show 76.87% selected equal-month precision, 57.58% recency equal-month precision, +19.28 percentage points, and the +14.13 to +24.23 exploratory interval. Pooled precision must be labeled separately. Selecting one month must blank the interval and pooled probability-quality cards; restore all months afterward. Check monthly chart values and the review-slot table against the frozen export. Capture screenshots only from the rendered report under `reports/figures/dashboard/`. **The owner reports completing the manual page and interaction check. Assistant inspection and screenshots remain unavailable.**
