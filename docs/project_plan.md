# Implementation plan

## Purpose and scope

This plan takes the project from source acquisition to a verified local portfolio
deliverable. It uses Python, PostgreSQL, Git, and Power BI Desktop. It does not
assume cloud services, paid products, GPUs, an API, an orchestration framework, or
an additional database.

dbt is optional. It should be considered only after the SQL model graph is large
enough that explicit lineage, reusable tests, and incremental model management
would provide a clear benefit over organized SQL files and a small Python runner.

All reported numbers must be generated from inspected data. No phase may present
provisional assumptions as findings.

## A. Ingestion and source-data audit

Phase A1 and A2 completed: the official workbook and archive were downloaded and
hashed; every sheet was audited; and all source rows were loaded into the local
PostgreSQL `raw` schema. Source and database totals reconcile in
`reports/raw_load_reconciliation.md`. The December 2010 multiset comparison is in
`reports/december_2010_overlap.md`. Phase B has since completed the canonical
selection, classification, and transformed views.

### Deliverables

- The original UCI download stored unchanged under `data/raw/` and excluded from
  version control.
- A provenance record containing the source URL, retrieval date, original file
  names, file sizes, and checksums.
- Reusable Python ingestion code that discovers and reads the actual source files
  without manual spreadsheet edits.
- A source audit covering sheet or file structure, column names, inferred types,
  row counts, date coverage, missingness, duplicates, identifier formats,
  quantity and price distributions, and cancellation indicators.
- Explicit cleaning decisions and data-quality checks derived from the audit.
- A reproducible load into PostgreSQL staging tables, retaining source lineage and
  enough raw values to diagnose parsing issues.

### Completion criteria

- A new local checkout with the documented prerequisites can ingest the unchanged
  source using one documented workflow.
- File checksums and source-to-staging row counts are recorded and reconcilable.
- Invalid or ambiguous records are measured and reported rather than silently
  discarded.
- Provisional metric definitions are updated to reflect observed source behavior.

## B. SQL models and reconciliation

Completed in Phase B: the canonical source rule, classification precedence,
invoice and reference views, monthly and customer purchase views, and a 42-check
reconciliation. See `docs/sql_models.md`, `docs/classification_rules.md`, and
`reports/phase_b_reconciliation.md`. The business queries were added in Phase C.

### Deliverables

- PostgreSQL schemas and tables for staging, cleaned transaction lines, invoices,
  customers, and any small derived dimensions justified by the data.
- Readable SQL transformations with documented rules for types, duplicate rows,
  missing identifiers, cancellations, non-merchandise stock codes, quantities,
  prices, and dates.
- Reconciliation queries from source rows to staging, cleaned models, and key
  aggregates.
- Database constraints and SQL or Python data-quality tests where the observed
  source makes them appropriate.
- Business-analysis SQL kept separately from reusable transformation SQL.

### Completion criteria

- Every excluded or reclassified population is counted by reason.
- Signed amounts, positive sales, cancellations, invoice counts, and customer
  counts reconcile across model layers within documented rules.
- Model grains and keys are explicit, and tests catch duplicate keys or broken
  relationships.
- Re-running transformations from staging produces the same results.

## C. Business analysis and customer cohorts

Completed in Phase C. Seven reusable queries in `sql/analysis/` produce
monthly sales, matched-year comparisons, customer concentration, cohorts,
first-purchase 60-day repeat, and a descriptive account-review list. Six figures
and small CSV tables are saved under `reports/`, with query provenance in
`reports/tables/query_manifest.json`. See the
[business findings](../reports/business_findings.md),
[analysis runbook](analysis_runbook.md), and
[Phase C verification](../reports/phase_c_checks.md). Product and geography
questions remain possible later extensions.

### Deliverables

- Sales trends at useful calendar grains with comparable-period context.
- Repeat-purchase, supported-credit, customer-concentration, and descriptive
  account-review analyses using the agreed definitions.
- Acquisition cohorts based on each identified customer's first eligible purchase.
- Customer retention matrices by cohort and elapsed period, with cohort sizes and
  observation-window caveats.
- Queries or small reports that trace headline figures back to governed models.

### Completion criteria

- Every chart and headline measure identifies its population, date grain, and
  cancellation treatment.
- Cohort denominators are stable and incomplete recent periods are visibly marked
  or excluded.
- Customer-level results handle missing customer identifiers explicitly.
- Findings are supported by saved queries or reproducible report generation.

## D. Historical customer snapshots and chronological splits

Completed in Phase D. The frozen schedule is in
[`config/phase_d_splits_v1.json`](../config/phase_d_splits_v1.json). The
proposed March 2010 training date lacked a full 90-day lookback and was removed
for coverage alone. SQL in `sql/prediction/` builds governed invoice and line
sources, point-in-time features, separate outcomes, and split membership. The
row-level export stays in ignored local storage. See the
[feature dictionary](feature_dictionary.md),
[runbook](phase_d_runbook.md), [audit](../reports/phase_d_audit.md), and
[fingerprint manifest](../reports/phase_d_manifest.json).

### Deliverables

- A documented snapshot grain and cadence that represent decisions the customer
  team could have made at each historical cutoff.
- Leakage-safe features based only on transactions known on or before each cutoff,
  including justified recency, frequency, monetary, cancellation, tenure, and
  trend measures.
- A binary label for an eligible repeat purchase during the following 60 days.
- Eligibility rules that require enough prior history and a complete future label
  window.
- Chronological train, validation, and final test periods, plus diagnostics for
  repeated customers and changing seasonal conditions.

### Completion criteria

- Automated tests demonstrate that feature timestamps never extend beyond their
  snapshot cutoff and label events occur strictly inside the future window.
- The latest eligible snapshot date leaves a complete 60-day observation window.
- Split boundaries are chronological, documented, and fixed before final model
  comparison.
- Snapshot counts, label rates, and customer overlap are reported for each split.

## E. Baselines, machine learning, and evaluation

Phase E1 is complete: the fixed training and May–June 2011 validation
comparison covers a constant probability reference, recency rule, recency-only
logistic regression, full-feature logistic regression, and CPU histogram
gradient boosting. The [frozen plan](../config/phase_e1_evaluation_v1.json),
[runbook](phase_e1_runbook.md), [validation findings](../reports/phase_e1_findings.md),
and [draft model card](../reports/phase_e1_model_card_draft.md) document the
settings and results. Phase E2 is complete: the chosen training-fitted
pipeline was evaluated once on August–October 2011 without retroactive tuning.
The [E2 runbook](phase_e2_runbook.md),
[historical-test findings](../reports/phase_e2_findings.md),
[updated model card](../reports/phase_e2_model_card.md), and
[verification](../reports/phase_e2_checks.md) record the fixed review comparison,
probability quality, and limits. The selected model exceeded recency in all three
test months, but its top-10% precision was lower than in validation and its
predicted repeat rate undercut the observed test rate.

### Deliverables

- Non-ML baselines, such as overall rate and simple recency or frequency ranking,
  that set a meaningful minimum standard.
- At least one interpretable probabilistic model, with more complex candidates
  added only when they offer a defensible improvement.
- A reproducible preprocessing and modelling pipeline fitted on training data only.
- Validation-based model selection and one final evaluation on the untouched
  chronological test period.
- Evaluation for ranking, probability quality, and the team's limited review
  capacity, including appropriate class-imbalance metrics, calibration, and
  precision or lift at practical review volumes.
- Segment and time-period error analysis, feature interpretation, and a model card
  describing intended use and limitations.

### Completion criteria

- The selected model is compared with the predeclared recency ranking and
  probability references on the same eligible snapshots and fixed test period.
- Metrics include uncertainty or stability checks where feasible and are not
  reduced to accuracy alone.
- The review threshold is presented as a capacity choice, not as a causal treatment
  policy.
- Model artifacts and predictions can be regenerated locally from governed inputs.

## F. Dashboard

The reproducible local exporter and 13 CSV tables reconcile
against governed PostgreSQL SQL and frozen E2 outputs (34 checks passed).
Power BI Desktop from Microsoft Store created a local PBIP with 13 imported
tables, 40 DAX measures, five governed business relationships, and four pages
with 56 visual definitions. Desktop loaded the data and rendered the first
sales card. The four page names and the complete-month page filter were seen
in Desktop. A separate PBIR/source validation passed 25 checks. Full rendered
assistant inspection, recorded slicer tests, and actual screenshots remain outstanding because
the computer-control connection failed during that gate. The project owner later
reported manually checking the pages and interactions. The
[dashboard guide](../dashboard/README.md) gives the exact checks, while the
[data dictionary](dashboard_data_dictionary.md),
[export reconciliation](../reports/phase_f_reconciliation.md), and
[report-source validation](../reports/phase_f_report_validation.json) record
completed data and source work. The report must show scoring date, eligible
population, review capacity, and the absence of outreach-effect evidence;
raw predicted probabilities are estimates, not calibrated operational
likelihoods.

A bounded Phase F3 reconnection attempt on 2026-12-08 failed at
`sky.list_apps()` with a missing native-pipe error. No current page or slicer
was inspected, no screenshot was captured, and the Desktop process was left
running to preserve any unsaved work. The [visual-verification record](../reports/phase_f_visual_verification.md)
lists the page checks and same-scope reconciliation targets. The project owner
subsequently reported manually checking the pages and interactions and finding
them correct. Record this as owner confirmation only; no assistant visual
inspection or screenshots are claimed.

### Deliverables

- A Power BI Desktop report connected to curated PostgreSQL outputs, preferably
  using a documented local Import workflow unless testing shows another mode is
  necessary.
- A concise executive overview, sales and cancellation trends, cohort retention,
  customer concentration, and a capacity-aware customer-prioritization view.
- Consistent metric names, filters, date logic, and cancellation treatment across
  Power BI, SQL, and Python.
- Visible refresh timestamp, population notes, and tooltips for definitions and
  important caveats.
- Dashboard screenshots or a small walkthrough suitable for a public portfolio.

### Completion criteria

- A local user can refresh the report using documented PostgreSQL connection steps.
- Displayed totals reconcile to saved SQL checks.
- Cohort and prioritization views remain legible and useful at realistic volumes.
- No paid Power BI publishing feature is required to inspect the project locally.

## G. Findings, documentation, and final verification

Phase G documentation is prepared: the [README](../README.md) now leads with
the business question, built components, measured findings, and a status table;
the [stakeholder memo](../reports/stakeholder_memo.md) separates observations,
investigations, historical model evidence, and proposed actions. The
[experiment proposal](outreach_experiment_proposal.md),
[interview guide](interview_guide.md), [demo script](demo_script.md),
[CV drafts](cv_bullets.md), and [two-path reproduction guide](reproduction_guide.md)
are available. The project owner reports completing the manual Power BI page
and interaction check. Assistant inspection and screenshots are unavailable.
See the [completion checklist](project_completion_checklist.md) and
[repository-readiness report](../reports/repository_readiness.md). Clean-machine
reproduction remains open.

### Deliverables

- A findings report separating observed evidence, interpretation, limitations, and
  recommendations.
- Recommendations tied to measurable patterns and operational capacity, without
  claiming untested causal impact.
- Updated README, data dictionary, metric definitions, runbook, model card, and
  dashboard guide.
- A final verification checklist covering fresh setup, ingestion, database build,
  tests, analysis regeneration, model evaluation, and dashboard reconciliation.
- A portfolio-ready repository containing code and small useful artifacts but no
  credentials, downloaded source data, or reproducible large outputs.

### Completion criteria

- All documented commands work from a clean local setup with the stated free
  prerequisites.
- Tests and reconciliation checks pass, and any accepted exception is quantified.
- Every claimed result points to a reproducible query, report, or evaluation.
- Limitations include transaction-data scope, identification gaps, observational
  modelling limits, and the absence of outreach-effect evidence.

## Open decisions

- Actual customer-team review capacity and contact permissions. Historical 10%
  and 20% budgets are evaluation scenarios, not staffing commitments.
- Whether a future experiment can recruit enough distinct, contactable accounts
  to detect a useful repeat-purchase effect.
- Whether dbt would offer enough lineage or testing benefit to justify its added
  setup; the current Python and SQL workflow does not require it.
- Any Power BI presentation or interaction correction found during the pending
  rendered-page inspection. The local CSV import mode and 13-table export are
  already authored, but the visual gate is not complete.
