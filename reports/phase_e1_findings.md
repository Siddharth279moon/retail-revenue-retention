# Phase E1 training and validation findings

This comparison uses the frozen [Phase D snapshots](phase_d_audit.md) and the
[evaluation plan](../config/phase_e1_evaluation_v1.json). Models fit **25,578**
training rows from April 2010–March 2011. The **3,846** validation rows are
from May and June 2011. The historical test remains reserved: its features and
labels were skipped before numeric parsing, and no test predictions or model
performance metrics were produced. Phase C previously examined aggregate
patterns across the historical dataset, so the test is reserved for modeling
rather than a wholly unseen dataset.

The target is a qualifying purchase in `[t, t + 60 days)`; inactivity means
`repeat_purchase_60d = 0`. Within each validation scoring month, the primary
decision measure ranks inactivity scores and reviews
`max(1, floor(0.10 × eligible accounts))`. May has 188 review slots among 1,889
accounts; June has 195 among 1,957. Customer ID breaks score ties
deterministically but is never a predictor. The headline measure gives each
month equal weight. Pooled precision instead weights by the number of reviewed
accounts.

## Complete candidate comparison

All candidates share the same eligible validation population and review budgets.
Percentages are equal-month means except pooled inactivity average precision;
Brier score and log loss are pooled repeat-purchase probability measures.
The complete numeric results, including recall, top-100/top-500, pooled review
measures, training diagnostics, and tie prevalence, are in
[`phase_e1_comparison.csv`](phase_e1_comparison.csv).

| Method and configuration | Top 10% precision | Top 20% precision | Inactivity AP, pooled | Brier | Log loss |
|---|---:|---:|---:|---:|---:|
| Constant training probability | 48.33% | 49.73% | 0.5060 | 0.2514 | 0.6960 |
| Recency rule | 66.85% | 63.48% | 0.5929 | — | — |
| Recency logistic, `C=0.1` | 66.85% | 63.48% | 0.5929 | 0.2437 | 0.6805 |
| Recency logistic, `C=1` | 66.85% | 63.48% | 0.5929 | 0.2437 | 0.6805 |
| Recency logistic, `C=10` | 66.85% | 63.48% | 0.5929 | 0.2437 | 0.6805 |
| Full logistic, `C=0.1` | **84.03%** | 81.11% | **0.7525** | **0.1942** | **0.5688** |
| Full logistic, `C=1` | 84.03% | 81.37% | 0.7520 | 0.1944 | 0.5692 |
| Full logistic, `C=10` | 84.03% | 81.24% | 0.7517 | 0.1946 | 0.5694 |
| Histogram boosting 1: 150 iterations, 15 leaves, rate 0.05, L2 0.1 | 82.76% | 78.75% | 0.7357 | 0.1963 | 0.5735 |
| Histogram boosting 2: 150 iterations, 31 leaves, rate 0.05, L2 1 | 80.96% | 78.88% | 0.7331 | 0.1974 | 0.5755 |
| Histogram boosting 3: 150 iterations, 15 leaves, rate 0.08, L2 1 | 80.92% | 78.09% | 0.7320 | 0.1972 | 0.5753 |

The constant baseline is a probability-quality reference; its customer-ID tie
ordering does not make it an account-ranking strategy. The recency rule is
ranking-only and has no Brier or log-loss value. Recency-only logistic produces
the same ranking as the recency rule here, while adding probabilities.

## Monthly review results and recommendation

| Scoring month | Inactivity prevalence | Top 10% slots | Recency true inactive / precision | Full logistic true inactive / precision | Full logistic recall |
|---|---:|---:|---:|---:|---:|
| May 2011 | 49.50% | 188 | 127 / 67.55% | 154 / 81.91% | 16.47% |
| June 2011 | 51.66% | 195 | 129 / 66.15% | 168 / 86.15% | 16.62% |

The recommended method for the next phase is **full-feature logistic regression
with `C=0.1`**, `max_iter=1000`, no class weighting, and seed 2026. It uses the
13 frozen SQL features. Twelve non-gap features receive `log1p` followed by
training-fitted standardization. The unavailable gap mean receives a
training-median imputation and an availability indicator, followed by
training-fitted standardization. No validation rows are used to fit these
transformations or coefficients.

Its 84.03% equal-month top-10% precision exceeds both the recency rule and
recency-only logistic at 66.85%, a **17.18 percentage-point** point-estimate
difference. The pooled top-10% comparison is 84.07% versus 66.84%, a distinct
weighting. At 20% capacity, the recommended model's equal-month precision and
recall are 81.11% and 32.03%; the recency rule's are 63.48% and 25.04%.
At top 100 per month, precision is 85.0% versus 64.5% and recall is 8.74%
versus 6.64%. At top 500, precision is 78.8% versus 62.3% and recall is
40.52% versus 32.00%.

The declared near-tie rule favors the simpler method when primary precision is
within one absolute percentage point. All three full-logistic settings tie on
top-10% precision, so `C=0.1` is chosen. The best boosting setting reaches
82.76%, below the selected model by 1.27 points; two validation months do not
establish a general advantage for either family. Training top-10% precision is
80.63% for the selected logistic model and 85.96% for the best boosting model;
these training figures are overfitting diagnostics, not selection results.

A paired customer-cluster bootstrap resampled customers 400 times, keeping
all of each sampled customer's validation observations together and giving
repeated draws separate copies. It recomputed each month's review budget and
the paired difference. The selected model minus recency rule difference had an
exploratory bootstrap mean of **17.05 points** and a 2.5th–97.5th percentile
interval of **11.82 to 23.30 points**. The recency-only logistic comparison is
identical because its ranking is identical. These intervals condition on the
already fitted models and the two observed months; they do not cover other
seasons, source changes, or prospective performance.

## Probability quality and behavior

The selected model's pooled repeat-purchase Brier score is **0.1942** and log
loss **0.5688**, versus **0.2437/0.6805** for recency-only logistic and
**0.2514/0.6960** for the constant reference. Pooled average precision is
**0.7829** for repeat purchasing and **0.7525** for inactivity, compared with
**0.5713** and **0.5929** for the recency rule. Its mean predicted repeat rate
is 49.31% in May versus 50.50% observed, and 50.26% in June versus 48.34%
observed. The [calibration figure](figures/phase_e1_calibration.png) uses ten
equal-count bins of 384–385 rows and shows modest bin-level departures, with
larger deviations near some high predicted probabilities. The
[calibration table](phase_e1_calibration.csv) records each bin and count.
These two months do not justify fitting a separate calibration model now;
probability stability should be reassessed before any operational probability
claim or threshold choice. No calibration step was fitted in E1.

The full logistic model's largest standardized transformed coefficients for
repeat purchasing are positive for purchase-gap observation count (+0.635),
average 90-day invoice value (+0.531), and 90-day invoice count (+0.439), and
negative for 90-day gross value (−0.490) and typical gap days (−0.233).
Gross value, invoice count, and average value are strongly related, so an
individual conditional coefficient—especially the negative gross coefficient—
should not be read as a standalone business effect. In the best boosting
model, shuffling typical gap days on validation reduces repeat-purchase
average precision by 0.126 on average across three repeats; shuffling gap
observation count reduces it by 0.033. Correlated predictors can hide or
redistribute importance, and neither analysis is causal.

The recency rule has 7.29% of validation rows in tied-score groups on average
across months; the selected logistic model has no exact score ties. Customer ID
is the deterministic metadata tie-break. It does not enter any estimator.

## Review errors and limits

Of the 188 accounts reviewed in May, 34 made a purchase despite being ranked
for inactivity review. In June, 27 of 195 did. One May reviewed account at
rank 4 had one purchase in the prior 90 days and 85.5 days of recency, yet
purchased within the outcome window. A May inactive account at rank 190 fell
just outside the 188-account budget; it had one recent-window invoice and no
available purchase-gap mean. A June reviewed account at rank 17 had 79.3 days
of recency but still purchased, while an inactive account at rank 196 sat just
outside that month's 195-account budget. These examples use only pre-score
features to describe the historical position; they do not explain why an
account did or did not purchase.

May and June are adjacent months with similar seasonal conditions. Customers
recur across scoring dates, and some 60-day outcome windows overlap. The
dataset does not establish true customer age, payment, profit, or whether
outreach changes behavior. An inactivity probability is `1 −` the predicted
repeat-purchase probability; it is not an outreach-effect estimate. No model
was refitted on validation, and no historical-test prediction or performance
metric was produced in this phase.
