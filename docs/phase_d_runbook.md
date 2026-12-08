# Phase D snapshot runbook

Phase D uses the existing local PostgreSQL cluster, Phase B views, and the
unchanged canonical workbook. Run from the project root with `.env` configured
and the project Python environment installed. The versioned scoring schedule is
[`config/phase_d_splits_v1.json`](../config/phase_d_splits_v1.json).

```powershell
.\.venv\Scripts\python.exe -u src\build_phase_d.py
.\.venv\Scripts\python.exe -u src\verify_phase_d.py
.\.venv\Scripts\python.exe -u src\build_phase_d.py --check-stable
```

The build executes `sql/prediction/01_schema.sql` through
`04_outcomes.sql`, then runs `05_model_export.sql`. It rebuilds only the
project's `prediction` schema tables and writes the row-level export to ignored
`data/processed/phase_d_model_export.csv`. The small, versionable
`reports/phase_d_manifest.json` records the workbook, configuration, source
policy, feature dictionary, and SQL hashes, plus the export row count and hash.
The verifier writes `reports/phase_d_audit.json`, `reports/phase_d_audit.md`,
and `reports/phase_d_checks.json`. Rebuild against unchanged inputs and compare
the export SHA-256 to confirm stable output.
The verifier includes isolated timestamp-boundary and future-mutation fixtures,
plus a truncation check that recomputes selected real snapshots from purchases
restricted to dates before their scoring timestamps.

## Frozen task and dates

At first-of-month midnight `t`, identified customers qualify when an eligible
merchandise purchase invoice occurs in `[t − 90 days, t)`. The binary outcome
is another eligible purchase invoice in `[t, t + 60 days)`. A purchase exactly
at `t` is an outcome, and one exactly at `t + 60 days` is outside it. The
dataset provides timestamps without a stated timezone; none is assigned here.
This is fixed-horizon observed purchasing, not permanent churn or an estimate
of responsiveness to outreach. A later inactivity-risk score may be calculated
as `1 − predicted repeat-purchase probability`.

Training uses monthly timestamps from **2010-04-01 through 2011-03-01**.
Validation uses **2011-05-01 and 2011-06-01**. The reserved historical test
uses **2011-08-01, 2011-09-01, and 2011-10-01**. April and July 2011 are
deliberately omitted between splits. The originally proposed 2010-03-01
training snapshot was removed solely because its 90-day lookback starts at
2009-12-01 00:00, before the first canonical timestamp at 07:45. The earliest
used lookback starts in January 2010. The final test outcome ends at
2011-11-30 00:00, before the incomplete December 2011 source period. The
latest training and validation outcomes end before the first timestamp of the
next split.

Phase C already examined aggregate patterns over the full historical dataset.
The test is reserved for later model comparisons, but it is not a completely
unseen dataset or prospective validation. Customers recur across scoring dates
and splits; adjacent 60-day windows within a split overlap. Evaluation must
account for this dependence and cannot be interpreted as generalization to
entirely new customers.

The [feature dictionary](feature_dictionary.md) gives formulas, lookbacks,
units, source, and NULL meanings. SQL preserves decimal precision. Product
and credit lines aggregate separately from invoice features to avoid join
multiplication. The feature query has no outcome dependency. Audit-only
timestamps support leakage checks; model development must exclude keys and
audit metadata as predictors. No outcomes were used to choose Phase D features.
