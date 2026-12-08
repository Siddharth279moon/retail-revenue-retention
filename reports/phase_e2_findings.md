# Phase E2 historical-test findings

The [frozen evaluation contract](../config/phase_e2_evaluation_v1.json) was written before test predictions. It selected the training-fitted full-feature logistic regression (`C=0.1`) from Phase E1 and fixed the August–October 2011 comparison with a descending-recency rule. The first completed run is recorded in the [manifest](phase_e2_manifest.json). It scored 6,083 eligible customer-month snapshots. No preprocessing or model fitting, tuning, or calibration was done in Phase E2.

An eligible snapshot is one identified customer at a first-of-month timestamp with at least one eligible merchandise purchase invoice in the prior 90 days. The outcome is another such invoice in `[t, t + 60 days)`. An inactive outcome is no qualifying purchase in that window, not permanent churn. Credit-only, non-merchandise, unresolved, and unidentified transactions do not qualify. Retained duplicate source rows follow the Phase B policy. The review budget is `max(1, floor(0.10 × eligible accounts))` within each month. Scores rank likely inactivity; customer ID breaks ties and is never a predictor.

## Monthly review comparison

| Scoring month | Eligible accounts | Inactivity prevalence | Review slots | Selected inactive found | Selected reviewed that purchased | Selected precision | Selected recall | Recency inactive found | Recency precision | Precision difference | Precision / prevalence |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Aug 2011 | 2,019 | 48.69% | 201 | 168 | 33 | 83.58% | 17.09% | 128 | 63.68% | +19.90 pp | 1.72× |
| Sep 2011 | 1,919 | 44.19% | 191 | 138 | 53 | 72.25% | 16.27% | 103 | 53.93% | +18.32 pp | 1.64× |
| Oct 2011 | 2,145 | 40.79% | 214 | 160 | 54 | 74.77% | 18.29% | 118 | 55.14% | +19.63 pp | 1.83× |

The **equal-month mean** top-10% inactivity precision is **76.87%** for the selected model and **57.58%** for recency, a **+19.28 percentage-point** difference. The model leads in all three months. Equal-month mean recall is 17.22%; a 10% review budget necessarily leaves most inactive accounts unreviewed. Across the 606 actual review slots, pooled precision is **76.90%** versus **57.59%**. This pooled measure weights months by their slot counts and is distinct from the declared equal-month primary measure. The full month-level arithmetic is in [the comparison CSV](phase_e2_comparison.csv).

The paired customer-cluster bootstrap (400 replicates, seed 2026) gives a selected-minus-recency mean difference of **+19.31 points** and an exploratory 2.5th–97.5th percentile interval of **+14.13 to +24.23 points**. Each sampled customer contributes all of their monthly rows together, and each replicate recalculates monthly review budgets. The interval conditions on these fitted models and these three observed historical months. It does not establish performance in a future season, at another retailer, or among an entirely new customer population.

## Other review capacities and ranking measures

At a 20% monthly capacity, the selected model has **70.29%** equal-month precision and **31.54%** recall, versus **55.23%** and **24.78%** for recency. At 100 accounts per month, precision is **78.67%** versus **59.67%**; at 500, it is **68.47%** versus **55.60%**. Each month has enough eligible accounts to support both fixed budgets. Pooled average precision is **0.7972** for repeat purchasing and **0.6675** for inactivity under the selected model; recency yields **0.6097** and **0.5222**. Average precision summarizes ranking across thresholds and has no operational review budget. Full per-month, equal-month, and pooled results are in [monthly](phase_e2_monthly.csv) and [aggregate](phase_e2_aggregate.csv) CSVs. The existing training-fitted recency-only logistic produces the same account ordering as the recency rule here. The constant training-rate reference has no meaningful ranking because all scores tie; no review precision is claimed for it.

## Probability quality and change from validation

| Method | Pooled Brier score ↓ | Pooled log loss ↓ | Mean predicted repeat | Observed repeat |
|---|---:|---:|---:|---:|
| Selected full logistic | 0.2044 | 0.5929 | 51.61% | 55.52% |
| Recency-only logistic | 0.2512 | 0.6964 | 45.91% | 55.52% |
| Constant training rate | 0.2568 | 0.7068 | 45.59% | 55.52% |

The selected model has better pooled Brier score and log loss than the two probability references, but its mean predicted repeat rate is **3.91 points below** the observed test rate. Its ten predeclared equal-count calibration bins contain 608–609 rows each; the [table](phase_e2_calibration.csv) records counts and rates, and the [plot](figures/phase_e2_calibration.png) shows the deviation. This is evidence against treating the raw probability as an exact account-level likelihood without further evaluation. No post-test calibration was fitted.

The selected model's equal-month top-10% precision fell from **84.03%** on May–June validation to **76.87%** on August–October test. Its Brier score rose from **0.1942** to **0.2044**, and log loss from **0.5688** to **0.5929**. Inactivity prevalence was 49.50% and 51.66% in validation, then 48.69%, 44.19%, and 40.79% in the test months. August test precision remained high, while September and October were lower. These differences coexist with changed month mix and prevalence; this analysis does not isolate a cause. Wholesale purchase cycles and seasonal demand can make a 60-day no-purchase label vary by account and month. Repeated customer snapshots also share purchase histories and sometimes outcome windows, so rows are not independent customers.

## Decision and limitations

The frozen model remains a **reasonable historical account-review aid** under the stated 10% capacity: it found more customers with no qualifying purchase than recency in each test month. A human team should investigate the accounts and use business context before outreach. The score estimates a transaction outcome, not whether an account is lost or whether contact would help. The 140 selected-review accounts that bought within 60 days across the three months illustrate that a high inactivity rank is not a certain outcome.

Source invoices do not show whether cash was collected, accounting profit, or actual customer lifetime value. Missing customer IDs remove some purchasing from this customer-level population; the source's retained duplicate lines and observed-first-purchase left censoring remain limitations. Phase C had already examined aggregate patterns across this full historical dataset, so the test is a reserved modeling evaluation, **not prospective validation**. No outreach assignment or outcome exists. Higher precision cannot establish reduced churn, higher revenue, or successful outreach. A future deployment should monitor monthly review precision, population drift, and calibration; any probability adjustment or policy change needs a separately specified development and evaluation design.

The [verification report](phase_e2_checks.md) records 16 passing checks and no failures. It checks frozen artifact lineage, class mapping, population equality, metric arithmetic, bins, and the no-overwrite guard. The [review figure](figures/phase_e2_review_precision.png) displays the three monthly primary comparisons.
