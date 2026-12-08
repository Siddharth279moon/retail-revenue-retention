# Phase E1 training and validation runbook

Use the project virtual environment and the existing Phase D export. No
PostgreSQL service is needed for this phase once the verified export exists.
The frozen evaluation plan is
[`config/phase_e1_evaluation_v1.json`](../config/phase_e1_evaluation_v1.json).
The Phase D export and its manifest must match; the runner verifies the export
SHA-256, workbook SHA-256, source policy, feature dictionary, SQL, and split
configuration hashes before fitting. It streams past test lines before parsing
their numeric features or labels. The 6,083 reserved test rows never enter fit,
selection, explanations, or validation output.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -u src\run_phase_e1.py
.\.venv\Scripts\python.exe -u src\verify_phase_e1.py
```

The runner fits the constant training-rate reference, a ranking-only recency
rule, three recency-only logistic pipelines, three full-feature logistic
pipelines, and three histogram gradient boosting pipelines. The exact settings
and random seed are in the frozen plan. The full logistic model applies `log1p`
to the 12 non-gap predictors and scales them using training data. The gap mean
uses a training-median imputation, a missing indicator, and training-fitted
scaling. Recency logistic scales recency on training only. Boosting uses native
missing-value handling, a fixed 150-iteration budget, and no automatic early
stopping. No class weighting, resampling, or separate probability calibration
is applied.

The primary metric is the equal-month mean of May and June inactivity
precision among each month's top `max(1, floor(0.1 × eligible accounts))`.
Top-20%, top-100, and top-500 reviews are computed within month. Customer ID
breaks tied scores deterministically but is not an input feature. Reported
pooled review measures sum true positives and reviewed slots across months;
they weight months by budget rather than equally. Brier, log loss, and
calibration apply only to methods with repeat-purchase probabilities. The
recency rule has no invented probability.

The runner chooses the highest primary metric, then considers candidates
within one absolute percentage point tied and favors the simpler method in
the plan's order. A 400-replicate paired customer-cluster bootstrap keeps all
May/June observations of each sampled customer together. Repeated sampled
customers appear as separate copies. Every replicate recalculates the review
budget in each month and the paired primary-metric difference. Its interval is
exploratory, conditional on fitted models and these two observed months.

Small versionable results are `reports/phase_e1_comparison.csv`,
`reports/phase_e1_monthly.csv`, `reports/phase_e1_calibration.csv`,
`reports/phase_e1_results.json`, two figures under `reports/figures/`, the
[findings](../reports/phase_e1_findings.md),
[draft model card](../reports/phase_e1_model_card_draft.md),
`reports/phase_e1_model_manifest.json`, and the verification report. Fitted
models and validation predictions live under ignored `data/processed/phase_e1/`.
The manifest records training row count, package versions, model and output
hashes, and the exact predictor allowlist. It does not include test metrics.

The two validation months have limited seasonal coverage. Phase C had already
examined aggregate patterns over the historical dataset. The later historical
test is a reserved model evaluation, not prospective validation or proof that
the model would improve retention through outreach.
