# Phase C analysis runbook

Run from the project root with the local PostgreSQL cluster running, `.env`
configured as described in [Windows setup](postgresql_windows.md), the Phase B
views built, and the project virtual environment installed from
`requirements.lock.txt`. The original workbook stays unchanged under ignored
`data/raw/`.

```powershell
.\.venv\Scripts\python.exe -u src\run_phase_c.py
.\.venv\Scripts\python.exe src\verify_phase_c.py
.\.venv\Scripts\python.exe src\plot_phase_c.py
.\.venv\Scripts\python.exe src\verify_phase_b.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

`run_phase_c.py` executes every `sql/analysis/*.sql` file and writes one small
CSV per query to `reports/tables/`. `query_manifest.json` records the workbook
SHA-256, SQL path and SHA-256, CSV path, columns, and row count. The runner
replaces its own CSV outputs on rerun. `plot_phase_c.py` reads those CSVs only;
it does no business metric computation. `verify_phase_c.py` writes JSON and
readable check reports and exits unsuccessfully if any check fails.

| SQL query | Output and role |
|---|---|
| `monthly_performance.sql` | Monthly gross, credits, net, invoices, identified purchase factors, ID coverage, and complete-month growth; figures 01, 02, 03, 06 |
| `comparable_years.sql` | Matched January–November 2010 and 2011 comparison |
| `customer_concentration.sql` | Complete-month identified-customer gross purchase shares; figure 04 |
| `concentration_periods.sql` | Full complete-period and matched-year ranking shares |
| `cohort_retention.sql` | First-observed-purchase monthly cohort grid; figure 05 |
| `repeat_within_60_days.sql` | First-purchase distinct-invoice repeat with full follow-up |
| `account_review.sql` | Descriptive top-50 account review list and full candidate count |

The query files are the definitions. The CSVs and six PNG figures are small
portfolio artifacts that can be inspected without a database. To check
determinism, rerun the query runner against the unchanged workbook and Phase B
models and compare CSV checksums. The report text is a measured interpretation
and should be reviewed when source data or classification rules change.

## Coverage and timing

The canonical timestamp range is 2009-12-01 07:45:00 through
2011-12-09 12:50:00. The first observed month begins on 1 December 2009.
December 2010 uses the second workbook sheet under the documented canonical
rule and is an interior complete month. December 2011 is the only partial
posting month. Growth rates require both the current and comparison months to
be complete. All monetary calculations retain PostgreSQL numeric precision;
money is rounded to two decimals in narrative presentation only.

Gross and net sales are different populations from customer-specific factors.
Gross purchase sales include missing-ID eligible merchandise lines. Credits
are a separate posting-period magnitude; net is gross minus that magnitude.
Identified-customer gross purchases alone have the exact multiplicative
customer × invoice frequency × invoice value identity. The missing-ID portion
is reported separately.

Monthly retention uses original cohort size as denominator and purchase
activity only. The query emits a rectangular grid with zero for a fully
observed month that has no active cohort members, and blanks for future or
partial observation. The earliest cohort may be left-censored. A customer can
skip a month and return. The separate 60-day measure requires the full window
after the first observed purchase timestamp through the inclusive timestamp
exactly 60 elapsed days later. A later line in the same invoice cannot qualify
because the source is reduced to distinct eligible purchase invoices first.

The account-review cutoff is 2011-12-01 00:00:00, the boundary after the
latest complete month. The recent interval is `[cutoff − 90 days, cutoff)`;
the preceding interval is `[cutoff − 180 days, cutoff − 90 days)`. The query
uses only identified purchases strictly before cutoff. At least two historical
and two preceding-window invoices are required, and recent invoice count must
be no more than half the preceding count. It provides a review list, not a
churn label or prediction.
