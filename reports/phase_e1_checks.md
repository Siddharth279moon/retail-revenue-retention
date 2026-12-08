# Phase E1 verification

Passed: 18; failed: 0.

- PASS — Phase D export and source fingerprints verified: workbook and policy files are also checked by the loader
- PASS — frozen E1 plan and implementation fingerprints verified: plan, runner, metrics, dependency lock
- PASS — reserved test rows skipped before feature/label parsing: 25,578 training, 3,846 validation, 6,083 skipped test rows
- PASS — only frozen validation months reach reported predictions and metrics: 11 methods × 3846 validation rows
- PASS — explicit predictor allowlist excludes keys, split, and label: 13 SQL-defined predictors only
- PASS — comparison covers the complete frozen candidate set: constant, recency, 6 logistic, 3 boosting
- PASS — probability methods have valid scores and recency has no invented probability: inactivity = 1 − repeat probability where defined
- PASS — recency rule has no Brier or log-loss value: ranking-only method
- PASS — constant baseline uses training repeat rate: no validation-fitted base rate
- PASS — all fitted artifacts have intact hashes and training-only provenance: 3 recency logistic, 3 full logistic, 3 boosting
- PASS — recency logistic scaling fitted on training only: one allowed recency predictor
- PASS — full logistic scaling and gap imputation use training only: log1p+scale, training median gap, missing indicator
- PASS — boosting uses frozen predictors and native missing-value handling: fixed iteration budget; no imputation or class weights
- PASS — saved and loaded selected model reproduces validation probabilities: full_logistic_c0.1
- PASS — class 1 mapping is repeat purchase: inactivity score is one minus class-1 probability
- PASS — 2011-05-01 review budgets and precision reproduce: n=1889; top 10% floor budget=188
- PASS — 2011-06-01 review budgets and precision reproduce: n=1957; top 10% floor budget=195
- PASS — equal-month primary metric matches monthly rows: May and June weighted equally
