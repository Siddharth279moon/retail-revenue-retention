# Model card: 60-day repeat purchase, historical-test evaluation

**Status:** Phase E1-selected training-fitted model evaluated once on the reserved August–October 2011 historical test. It is a portfolio analysis and is not deployed or calibrated for operational probability use.

**Intended use:** At a first-of-month timestamp, rank identified customers with an eligible merchandise purchase invoice in the prior 90 days for investigation by a limited-capacity customer team. The model estimates an eligible purchase invoice in `[t, t + 60 days)`; `1 − repeat probability` ranks possible inactivity. It does not estimate permanent churn or the effect of outreach. The [metric definitions](../docs/metric_definitions.md) specify transaction categories, missing IDs, and window boundaries.

**Data and split:** Canonical UCI Online Retail II transactions yield 25,578 training customer-month snapshots from April 2010–March 2011, 3,846 validation snapshots from May–June 2011, and 6,083 historical-test snapshots from August–October 2011. Each snapshot has a complete prior 90-day eligibility window and future 60-day label window. Customers may appear in multiple months. The [Phase D manifest](phase_d_manifest.json) and [E2 configuration](../config/phase_e2_evaluation_v1.json) freeze input fingerprints, dates, and predictor order.

**Selected pipeline:** Logistic regression with `C=0.1`, `max_iter=1000`, seed 2026, and no class weighting. The 13 SQL-defined predictors are listed in the [feature dictionary](../docs/feature_dictionary.md). Non-gap features receive `log1p` and training-fitted scaling; the purchase-gap mean uses training-median imputation, a missing indicator, and training-fitted scaling. The entire pipeline was fitted on training data only. Customer ID, scoring date, split, label, and lineage are metadata, never predictors. The saved model SHA-256 is `435f7ffb414c71718133c07599b80a326a7c578594b0a0e140ea5de691dbc356`.

| Evidence | May–June validation | August–October historical test |
|---|---:|---:|
| Equal-month top-10% inactivity precision, selected | 84.03% | 76.87% |
| Equal-month top-10% inactivity precision, recency rule | 66.85% | 57.58% |
| Selected minus recency | +17.18 pp | +19.28 pp |
| Selected pooled repeat Brier score | 0.1942 | 0.2044 |
| Selected pooled repeat log loss | 0.5688 | 0.5929 |

Validation selected the configuration; the test did not choose or modify it. On test, the model exceeds recency in each month. The exploratory paired customer-cluster bootstrap difference interval is **+14.13 to +24.23 points** (400 replicates), conditional on the fitted models and three observed months. The test pooled mean predicted repeat rate is **51.61%**, below the **55.52%** observed rate. The [E1 findings](phase_e1_findings.md) and [E2 findings](phase_e2_findings.md) give the monthly counts, secondary metrics, and calibration evidence. The [E2 manifest](phase_e2_manifest.json) records the initial run and output hashes.

**Known limits:** This is one retailer and three historical test months. Phase C had already examined aggregate patterns over the full source, so this is not prospective validation. Missing customer IDs exclude purchases from customer-level eligibility and outcomes. Source duplicates remain under the documented policy. First-observed tenure is left-censored. Wholesale and seasonal purchase cycles can change the meaning of a 60-day pause. Repeated snapshots are dependent. The selected probabilities underpredict the observed test repeat rate, and no calibration fitting occurred. The model observes purchases, not cash, profit, customer lifetime value, account intent, or outreach outcomes.

**Use decision:** The ranking can support human account review at the stated capacity with monthly monitoring. Do not interpret the probability as a guaranteed likelihood, describe a no-purchase outcome as confirmed churn, or claim that using the model improves retention. A later probability calibration, policy change, or deployment would require a separate development plan and fresh evaluation evidence.
