# Draft model card: 60-day repeat purchase

**Status:** Phase E1 candidate selected using training and May–June 2011
validation only. Historical-test evaluation, deployment, and outreach-effect
testing have not occurred.

**Intended use:** Rank identified customers who purchased in the preceding
90 days for a capacity-limited investigation of possible inactivity. At a
first-of-month scoring timestamp `t`, the model estimates the chance of at
least one eligible merchandise purchase invoice in `[t, t + 60 days)`.
Displayed inactivity probability would be `1 − repeat probability`. It must
not be described as permanent churn probability or a causal outreach effect.

**Training data:** 25,578 customer-month snapshots from April 2010–March 2011,
drawn from the canonical UCI Online Retail II workbook and governed Phase B
transaction definitions. Validation contains 3,846 rows from May–June 2011.
The Phase D source and output hashes are recorded in
[`phase_d_manifest.json`](phase_d_manifest.json). Fitted artifacts and their
training-only provenance are recorded in
[`phase_e1_model_manifest.json`](phase_e1_model_manifest.json). The 6,083
historical-test rows are reserved for the next phase.

**Selected configuration:** Logistic regression, `C=0.1`, `max_iter=1000`,
seed 2026, no class weighting. The 13 SQL-defined features are listed in the
[feature dictionary](../docs/feature_dictionary.md). `customer_id`, scoring
timestamp, split, labels, and lineage are not predictors. Non-gap features
receive `log1p` and training-fitted scaling. The gap mean is imputed from the
training median with an explicit missing indicator, then scaled using training
data. All monetary feature calculations originate in SQL and are converted to
floating point only for scikit-learn.

**Validation evidence:** Mean monthly inactivity precision at the top 10%
review budget is 84.03% (81.91% in May; 86.15% in June), with mean monthly
recall 16.54%. The recency rule and recency-only logistic benchmark each reach
66.85% precision. Pooled Brier score for repeat probability is 0.1942 and
pooled log loss is 0.5688. See the
[full findings](phase_e1_findings.md) for secondary measures, calibration,
paired bootstrap uncertainty, and examples of errors.

**Limitations:** Validation spans only two adjacent months. Repeated customers
and overlapping outcome windows make rows dependent. First-observed tenure is
left-censored. Some purchases have no customer identifier and cannot enter the
customer-level population. Wholesale purchase cadence may differ by account
type. Original source duplicates are retained by policy. Probability
calibration and performance in another season remain uncertain. No outreach
outcome is observed, so ranking performance cannot establish retention impact.

**Next gate:** Evaluate the already chosen training-fitted pipeline once on
the reserved historical test. Decide whether probability calibration needs a
separate fitting design before presenting probabilities operationally. Do not
retroactively tune E1 features or settings using test results.
