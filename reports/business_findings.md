# Phase C business findings

Amounts are sterling invoice-line values, rounded only after aggregation. The
canonical source runs from 1 December 2009 at 07:45 through 9 December 2011 at
12:50. December 2011 is partial and is excluded from full-month and matched-year
comparisons. December 2010 is complete under the documented second-sheet source
selection. Gross sales include eligible merchandise purchases with missing
customer IDs. Credits are supported merchandise credits posted in the stated
period, not necessarily credits for purchases made then. See
[metric definitions](../docs/metric_definitions.md) and the
[SQL output manifest](tables/query_manifest.json).

Across the entire canonical source, eligible gross merchandise purchases total
£19,700,954.46; supported merchandise credits total £719,692.94 in magnitude,
and net merchandise sales are £18,981,261.52. Gross purchases with missing
customer IDs are £2,576,013.46. Separate excluded categories include
non-merchandise adjustments (signed −£73,389.51), unresolved entries
(£1,890.11), and zero-value entries (£0.00); no other-negative-adjustment rows
were observed. These exclusions are not silently folded into net sales. The
[Phase B reconciliation](phase_b_reconciliation.md) gives exact values and counts.

## 1. How did comparable sales change?

**Question.** Did merchandise purchase value improve in like calendar windows?

**Observation.** January–November gross purchases were £8,628,418.42 in 2010
and £8,878,008.02 in 2011, an increase of 2.89%. Posted credits rose from
£221,407.48 to £286,989.56 (29.62%). Net merchandise sales therefore rose
from £8,407,010.94 to £8,591,018.46 (2.19%). November 2011 had the highest
fully observed monthly gross purchases, £1,457,745.53.

**Interpretation and limits.** The gross increase was modest and the higher
credit magnitude reduced the net increase. Holiday seasonality is visible, so
the November peak is not evidence of a lasting growth trend. The credit posting
month need not match the original purchase month, and this is not an order-return
rate or recognized revenue.

**Action.** Review the composition and original-invoice references of the
largest credit months before changing cancellation policy. Use matched calendar
windows for routine trend reporting.

Sources: `comparable_years.sql`, `monthly_performance.sql`; figures 01 and 06.

## 2. What changed among identified purchasing customers?

**Question.** Did customer count, purchase frequency, or invoice value change?

**Observation.** In the January–November windows, identified gross purchases
were £7,682,808.12 in 2010 and £7,680,345.50 in 2011 (−0.03%). Active
identified customers changed from 4,127 to 4,168. Their purchase invoices
changed from 16,695 to 16,232. Invoices per active customer fell from 4.045 to
3.894 (−3.73%), while average identified purchase invoice value rose from
£460.19 to £473.16 (+2.82%). The exact identity is identified gross purchases
= active identified customers × invoices per active customer × average
identified purchase invoice value.

**Interpretation and limits.** More identified customers and larger average
invoices coincided with fewer invoices per customer. This is an arithmetic
description, not proof that any factor caused another. Missing-ID purchase sales
rose from £945,610.30 to £1,197,662.52; identified coverage of total gross
purchases fell from 89.04% to 86.51%.

**Action.** Investigate the missing-ID workflow and segment invoice frequency
by established account type before treating the frequency change as weakened
customer demand.

Sources: `comparable_years.sql`, `monthly_performance.sql`; figures 02 and 03.

## 3. How dependent are observed sales on large accounts?

**Question.** Is identified purchase value concentrated, and did that change?

**Observation.** Ranked by January–November identified gross merchandise
purchases, the top 10 customers represented 16.29% in 2010 and 17.00% in 2011.
The top 1% represented 28.18% and 30.92%, respectively. The top 10%
represented 58.75% and 60.03%. The top 1% contains 42 customers in each
window, because the count is `CEIL(1% × identified purchasing customers)`.

**Interpretation and limits.** Concentration increased on this gross-purchase
basis. These shares exclude unidentified purchase value, which was 10.96% of
all gross purchases in the 2010 window and 13.49% in the 2011 window. This
retailer serves wholesalers, so a large account is not inherently anomalous.
Credit activity is not netted into this ranking.

**Action.** Review reliance on large accounts alongside account type and
purchase cadence. Monitor the identified coverage share so changes in ID
capture do not distort concentration interpretation.

Sources: `concentration_periods.sql`, `customer_concentration.sql`; figure 04.

## 4. What does observed repeat purchasing say about cohorts?

**Question.** How many first-observed purchasers made another distinct invoice
within 60 days?

**Observation.** Of 5,852 identified customers with a first observed eligible
purchase, 5,492 had a complete 60-day follow-up window. Among those eligible
customers, 2,064 made another distinct eligible purchase invoice strictly after
the first invoice timestamp and no later than 60 elapsed days: 37.58%. The
October 2011 cohort has only 80 of 221 customers eligible; November and December
2011 have no eligible customers. Their 60-day rates are therefore not shown.

**Interpretation and limits.** The earliest cohort may contain customers who
purchased before the dataset started. Monthly retention counts purchase activity
in each calendar month against the original cohort size; customers can skip a
month and return. These are first-*observed* cohorts, not confirmed acquisition
cohorts. A 60-day first-purchase rate is descriptive and is distinct from the
future snapshot prediction target.

**Action.** Compare cohorts at the same observed age and complete follow-up.
Investigate whether the customer team can act on a useful first-purchase window
before designing any outreach test.

Sources: `cohort_retention.sql`, `repeat_within_60_days.sql`; figure 05.

## 5. Which accounts merit an activity review?

**Question.** Can the customer team examine a transparent shortlist without
calling anyone churned?

**Observation.** At the latest complete-month boundary, 1 December 2011, 350
identified accounts met this descriptive rule: at least two observed historical
purchase invoices, at least two invoices in the preceding 90 days, and no more
than half as many in the most recent 90 days. The saved table shows the first 50
ranked by preceding-window gross purchases, with recency, historical invoice
count and purchase value, and both window counts and values. All inputs are
strictly before the cutoff.

**Interpretation and limits.** This identifies a change in observed purchasing,
not permanent churn or a future prediction label. Wholesale purchasing may be
irregular or seasonal; some accounts have limited observed history. The ranking
is a review aid, not evidence that outreach will improve retention.

**Action.** Have the team inspect a small sample of the 50 accounts with context
about seasonality and account type. Record dispositions and review capacity
before using a predictive ranking in a later phase.

Source: `account_review.sql`; table `account_review.csv`.

## Shared limitations

The canonical SQL retains exact duplicate source rows under the Phase B policy;
[duplicate sensitivity](duplicate_sensitivity.md) quantifies the alternative.
Customer identifiers are missing on some eligible purchases. The source lacks
confirmed payment, fulfillment, product cost, and outreach outcomes. Invoice
amounts therefore do not measure cash collected, profit, or actual customer
lifetime value, and observational purchasing patterns do not establish an
outreach effect.
