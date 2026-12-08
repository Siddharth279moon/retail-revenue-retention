# Metric definitions

## Status of this document

The Phase B and Phase C definitions below are implemented in PostgreSQL and
reconciled in [the model report](../reports/phase_b_reconciliation.md) and
[Phase C checks](../reports/phase_c_checks.md). Definitions later in
this document marked **Provisional** remain plans for future phases. The
[source audit](../reports/data_quality_audit.md) records source values without
cleaning them.

Unless a metric states otherwise, amounts describe invoice-line values derived
from the dataset. They do not measure cash collected, accounting revenue under a
specific standard, gross margin, profit, or actual customer lifetime value.

## Implemented Phase B policy

All monetary values use decimal-safe `quantity × price` from the source, in
sterling as described by UCI. SQL retains source decimal precision; presentation
may round after aggregation. Tax treatment is unknown. The date basis is the
observed `InvoiceDate` on each line, without an assumed timezone. Credits stay
in their observed posting month. The population is the selected canonical
workbook rows described in [source selection](source_selection.md). The exact
category precedence and code mapping are in [classification rules](classification_rules.md).

| Metric | Business meaning and formula | Included and excluded categories | Grain and missing-ID treatment | Limits |
|---|---|---|---|---|
| Gross eligible merchandise sales | Positive invoice-line value from merchandise purchases: `SUM(quantity × price)` | `merchandise_purchase` only; credits, non-merchandise, zero-value, and unresolved excluded | Line sum for a stated posting period; includes otherwise eligible lines with missing customer ID | Not cash collected or accounting revenue |
| Merchandise credit amount | Magnitude of supported merchandise credits: `-SUM(quantity × price)`; reported as a positive magnitude | `merchandise_credit` only; signed SQL amount remains negative | Line sum in the credit's observed posting period; missing customer ID allowed | C prefix and negative quantity do not prove goods returned or cash refunded |
| Other adjustments | Signed `SUM(quantity × price)` for non-merchandise entries, with other negative adjustments and unresolved entries shown separately | `non_merchandise_adjustment`; `other_negative_adjustment` and `unresolved` are separate columns, never folded into sales | Line sum for a stated posting period; missing customer ID allowed | Code mapping is analytical and may need refinement |
| Net merchandise sales | Gross eligible merchandise sales minus positive merchandise credit amount; equivalently sum of signed purchase and credit lines | `merchandise_purchase` and `merchandise_credit`; all other categories excluded | Line sum for a stated posting period; missing customer ID allowed | Transaction-based net measure, not recognized revenue or profit |
| Eligible purchase invoice count | Number of distinct invoice numbers containing at least one `merchandise_purchase` line | Purchase lines determine eligibility; a credit-only invoice is excluded | Invoice grain for a stated posting period; unidentified invoices included | Invoice number was checked for customer conflicts; line timestamps within 83 invoices differ by up to nine minutes |
| Average eligible purchase invoice value | Gross eligible merchandise sales divided by eligible purchase invoice count for the same population and period | Uses purchase lines and purchase invoices only; credits excluded | Invoice-denominator measure; unidentified invoices included | Monthly comparisons use line posting dates; no invoice spans two calendar days in this source |
| Active identified customers | Distinct non-null customer IDs with an eligible purchase invoice in the stated period | `merchandise_purchase` only | Customer grain; missing IDs excluded | Observed purchasing, not contractual activity |
| Repeat identified customers | Identified customers with at least two distinct eligible purchase invoices in the stated period | `merchandise_purchase` only | Customer grain; missing IDs excluded | Multiple lines on one invoice are not a repeat purchase |
| First observed eligible purchase | Earliest line timestamp of an identified customer's eligible purchase invoice in the observed source | `merchandise_purchase` only | Customer grain; missing IDs excluded | Left-censored by the dataset start; not proof of true acquisition |

`core.monthly_merchandise_summary` supplies posting-month line measures;
`core.invoice_summary` supplies invoice counts and invoice totals;
`core.customer_purchase_history` and `core.customer_purchase_summary` supply
identified customer measures. A period-specific metric must apply the same date
and category filters to its numerator and denominator.

## Implemented Phase C analysis definitions

The canonical timestamp range is 2009-12-01 07:45:00 through
2011-12-09 12:50:00. December 2011 is a partial posting month; December 2010
is complete because the canonical selection uses the second workbook sheet.
Ordinary month-over-month and year-over-year growth appears only when both
compared months are complete. The comparable annual window is January through
November in each of 2010 and 2011.

| Metric | Implemented definition | Population and limit |
|---|---|---|
| Identified gross purchase sales | Sum of eligible positive merchandise purchase invoice value for non-null customer IDs | Customer purchase history, by first invoice-line month; excludes credits and unidentified purchases |
| Unidentified gross purchase sales | All gross eligible merchandise sales minus identified gross purchase sales | Eligible positive merchandise purchases with missing customer ID; retained in total gross |
| Identified sales factors | Identified gross = active identified purchasing customers × identified purchase invoices / active customers × identified gross / identified purchase invoices | Every factor uses the same period and identified eligible purchase population; arithmetic relationship, not causal attribution |
| Same-month credit-to-gross ratio | Positive magnitude of supported merchandise credits posted in a month / gross eligible merchandise purchases posted in that month | All customer IDs; does not link credits to original orders or measure a true order-return rate |
| Customer concentration | Gross eligible purchase amount of the highest-ranked identified customers / gross eligible purchase amount of all identified customers in the stated period | Rank descending by gross amount, breaking ties by customer ID; top 1% and top 10% counts are `GREATEST(1, CEIL(percentage × identified customer count))`; missing IDs are excluded from both ranking and denominator |
| First-observed-purchase cohort | Calendar month of each identified customer's earliest eligible positive merchandise purchase invoice in canonical data | Each customer enters one cohort; December 2009 is potentially left-censored and December 2011 has partial acquisition observation; not confirmed new-customer acquisition |
| Monthly cohort activity | Distinct original-cohort customers with at least one eligible purchase invoice in activity calendar month / original cohort size | Index 0 is first observed month; fully observable zero counts are zero, future and partial-month cells blank; credit-only activity does not count; customers may skip and later return |
| First-purchase repeat within 60 days | Among first-observed customers whose first invoice timestamp + 60 elapsed days is no later than the final canonical timestamp, share with another distinct eligible purchase invoice timestamp strictly after the first and no later than first timestamp + 60 days | Non-null customer IDs, complete individual follow-up only. Same-invoice lines and same-timestamp invoices do not count. This descriptive cohort measure differs from the future snapshot prediction target |
| Account-review shortlist | Identified accounts with ≥2 historical purchase invoices, ≥2 invoices in the preceding 90 days, and recent 90-day invoice count ≤ half the preceding count | Cutoff is 2011-12-01 00:00:00; all purchases strictly before cutoff. Recent `[cutoff−90 days, cutoff)`, preceding `[cutoff−180 days, cutoff−90 days)`. Report shows 50 highest preceding-window gross purchasers and full candidate count. Not a churn label |

SQL sources and CSV outputs are mapped in [the analysis runbook](analysis_runbook.md).
Monetary calculations retain full source decimal precision until presentation,
when aggregate values are rounded to two decimals.

## Implemented Phase D prediction dataset definitions

The unit is one identified customer at a first-of-month scoring timestamp `t`
at 00:00, under the source timestamp convention with no invented timezone.
An eligible customer has at least one Phase B merchandise purchase invoice in
`[t − 90 days, t)`. `repeat_purchase_60d` is 1 for at least one eligible
merchandise purchase invoice in `[t, t + 60 days)`, otherwise 0. Credit-only,
unresolved, non-merchandise, and unidentified transactions do not qualify.
A purchase exactly at `t` belongs to the outcome; one exactly at `t + 60 days`
does not. All selected snapshots have full lookback and follow-up coverage.
This outcome concerns a fixed horizon, not permanent churn or outreach response.

Training dates are 2010-04-01 through 2011-03-01 monthly; validation dates are
2011-05-01 and 2011-06-01; reserved historical test dates are 2011-08-01,
2011-09-01, and 2011-10-01. The originally proposed March 2010 snapshot lacked
7 hours 45 minutes of its first 90-day lookback and was omitted for coverage
alone. The full schedule and explanation are in the
[versioned configuration](../config/phase_d_splits_v1.json).

Feature formulas, lookbacks, units, and NULL handling are specified in the
[feature dictionary](feature_dictionary.md). All features use transactions
strictly before `t`; the separate outcome table reads `[t, t + 60 days)`.
Customer ID and scoring timestamp remain keys, not features. Posted credits
are a separate 90-day historical magnitude and do not rewrite earlier gross
purchase values. The Phase C first-purchase 60-day repeat rate has a different
population and interval boundary and must not be relabeled as this snapshot
outcome. The [Phase D runbook](phase_d_runbook.md) describes the build.

## Implemented Phase E review and probability metrics

Phase E uses the Phase D eligible customer-month snapshots and the same binary
`repeat_purchase_60d` outcome defined above. At each scoring month, inactivity
is `1 − repeat_purchase_60d`; a review list ranks the saved model's
`1 − repeat_purchase_probability` or the descending historical recency rule.
Customer ID breaks exact score ties in ascending order but is never a feature.
The constant training-rate probability is a probability-quality reference,
not an account-review ranking.

For a fraction `f`, the monthly review budget is
`max(1, floor(f × eligible customer-month snapshots))`. Fixed top-100 and
top-500 budgets are also applied within each month when supported. Review
precision is inactive reviewed accounts / reviewed accounts. Inactivity recall
is inactive reviewed accounts / all inactive eligible accounts in that month.
Observed inactivity prevalence is all inactive eligible accounts / all eligible
accounts in the month. Precision divided by prevalence measures enrichment,
not a causal treatment effect. Reviewed accounts that purchased are review
slots minus inactive reviewed accounts. The Phase E primary metric is the
equal-weighted mean of monthly top-10% inactivity precision; a pooled review
metric instead sums numerator and denominator across months. The 10% capacity
is an evaluation assumption pending actual team capacity, not a proposed
outreach policy.

Average precision is reported separately for the repeat and inactivity labels
over the eligible snapshots. Brier score and log loss assess the class-1
repeat-purchase probability only and are undefined for the recency rule.
Calibration sorts probability predictions into the fixed Phase E1 ten
equal-count bins, reports bin counts, mean predicted repeat probability, and
observed repeat share; a constant probability uses one bin. The Phase E2
historical test uses August–October 2011 without refitting. See the
[Phase E2 runbook](phase_e2_runbook.md) and
[findings](../reports/phase_e2_findings.md) for its results and limitations.

## Superseded A1 metric proposals

The following old proposals are superseded where Phase B, C, or D definitions
above differ. They remain as planning history for work not yet implemented.

## Common fields and populations

### Line amount

**Provisional — inspect data**

`line_amount = quantity * unit_price`

In this workbook the source columns are `Quantity` and `Price`; `unit_price` is
the proposed normalized name for `Price`. UCI describes prices as sterling. The
tax treatment and meaning of special stock codes still need verification. SQL
should use a fixed-precision numeric type after the source ranges are reviewed.

### Eligible purchase line

**Provisional — inspect data**

A merchandise line associated with a non-cancelled invoice and a positive quantity
and price. The source audit must determine whether zero-price lines, adjustments,
postage, discounts, fees, tests, or other special codes belong in sales measures.
No ambiguous line will be dropped without a counted exclusion reason.

### Eligible purchase invoice

**Provisional — inspect data**

A distinct invoice containing at least one eligible purchase line. Invoice identity
may require a composite key if invoice identifiers are not globally unique across
sheets or years. The observed December 2010 overlap must not create two copies
of the same invoice during loading.

### Identified customer

**Provisional — inspect data**

A transaction with a non-missing, valid customer identifier after lossless
normalization. Customer-level metrics use identified customers only. Missing-ID
transactions remain measurable in sales reconciliations and their share is always
reported.

### Cancellation or return line

**Provisional — inspect data**

A line identified by the dataset's observed cancellation convention, potentially
an invoice prefix, negative quantity, or both. The audit will establish a clear
classification hierarchy and measure disagreements between indicators. A reversal
will be linked to an original purchase only when the data supports an unambiguous
match.

## Sales and order metrics

### Gross positive sales amount

**Provisional — inspect data**

Sum of positive `line_amount` across eligible purchase lines. It excludes
cancellations rather than offsetting them.

### Cancellation amount

**Provisional — inspect data**

Absolute value of signed line amounts classified as cancellations or returns.
Whether this includes every negative line or only reliably classified merchandise
reversals depends on the source audit.

### Net transaction amount

**Provisional — inspect data**

Sum of signed line amounts across the agreed transaction population, so classified
cancellations reduce the total. The final name may change if the data cannot
support a defensible net-sales interpretation.

### Orders

**Provisional — inspect data**

Count of distinct eligible purchase invoices. This is an invoice count, not a count
of shipped, paid, or fulfilled orders unless the source documentation proves those
states.

### Average order value

**Provisional — inspect data**

`gross positive sales amount / eligible purchase invoices`

This invoice-based definition excludes cancellation invoices. A separate net
amount per order may be shown only with a distinct name.

### Units purchased

**Provisional — inspect data**

Sum of positive quantities over eligible purchase lines. Different stock codes may
represent unlike unit types, so aggregation is descriptive rather than a physical
volume measure.

### Cancellation rate by invoice

**Provisional — inspect data**

`distinct cancellation invoices / distinct purchase and cancellation invoices`

This measures the share of invoice records classified as cancellations, not the
share of original orders later cancelled. A matched-order cancellation rate should
be created only if reversals can be linked reliably.

### Cancellation amount rate

**Provisional — inspect data**

`cancellation amount / gross positive sales amount`

The numerator and denominator must use the same time and product population. Values
can exceed intuitive bounds when cancellations refer to purchases from another
period, so period-based interpretation needs care.

## Customer metrics

### First purchase date

**Provisional — inspect data**

Earliest date or timestamp of an identified customer's eligible purchase invoice
within the complete observed dataset. It is an observed first purchase, not proof
that the retailer had never seen the customer before the dataset begins.

### Repeat customer

**Provisional — inspect data**

An identified customer with at least two distinct eligible purchase invoices in
the stated observation period. Multiple lines on one invoice do not count as repeat
purchasing.

### Repeat-customer rate

**Provisional — inspect data**

`identified repeat customers / identified purchasing customers`

The period must be stated. Full-dataset and acquisition-window versions answer
different questions and must not share a label.

### Customer sales concentration

**Provisional — inspect data**

For a stated period, the gross positive sales amount from the top `N` identified
customers, or top stated percentage of identified customers, divided by gross
positive sales from all identified customers. Unknown-customer sales are excluded
from both numerator and denominator and reported separately. Ranking ties require
a deterministic rule.

### Recency, frequency, and monetary features

**Provisional — inspect data**

- Recency: elapsed time from the snapshot cutoff to the customer's most recent
  eligible purchase at or before that cutoff.
- Frequency: distinct eligible purchase invoices in a stated lookback window.
- Monetary: gross positive sales amount in a stated lookback window.

Feature windows and cutoff inclusivity will be fixed during snapshot design. These
are historical transaction summaries, not customer lifetime value.

## Provisional future metrics

### Cohort and retention metrics

### Acquisition cohort

**Provisional — inspect data**

Calendar period containing an identified customer's observed first eligible
purchase. Monthly cohorts are the initial candidate, subject to date coverage and
volume.

### Cohort index

**Provisional — inspect data**

Number of calendar periods between the acquisition cohort period and an activity
period. Acquisition is index 0. Calendar-month difference, not a fixed number of
days, is the initial monthly definition.

### Customer retention rate

**Provisional — inspect data**

`customers from a cohort with >= 1 eligible purchase in cohort index k / customers in the original cohort`

The denominator stays fixed at the original identified cohort size. This is logo
retention based on observed purchasing, not contractual retention or revenue
retention. Periods without a complete observation window are marked incomplete or
omitted rather than treated as zero.

### Prediction target and evaluation

### Snapshot

**Superseded.** The implemented Phase D unit, cadence, and eligibility are
defined above and in the feature dictionary.

### Repeat purchase within 60 days

**Superseded.** The implemented Phase D outcome uses `[t, t + 60 days)` with
complete follow-up, as defined above. Features end strictly before `t`.

### Model score

Estimated probability or ranking score for the 60-day repeat-purchase label. The
score is not a causal estimate of outreach impact. Because the business problem is
phrased around weakening activity, the dashboard may display `1 - repeat purchase
probability` as an inactivity-risk view, with naming and calibration clearly
documented.

### Capacity-based evaluation

**Superseded for Phase E evaluation; business capacity still unresolved**

At each evaluation cutoff, rank eligible snapshots by the operational score and
evaluate precision, recall, and lift within the number or percentage of accounts
the team can review. Final cutoffs require a realistic review capacity. Ranking
metrics, probability calibration, and class-imbalance-aware metrics will also be
reported; plain accuracy is insufficient.

## Unresolved questions

1. What files, sheets, columns, types, and date precision are actually present?
2. Is invoice identity unique across the full source, or only within a file or
   reporting year?
3. Which cancellation indicators exist, and do they agree with quantity signs?
4. Can cancellations be linked reliably to original invoices and purchase dates?
5. What do zero or negative prices, zero quantities, missing descriptions, and
   special stock codes represent?
6. Are apparent duplicate rows true duplicates, repeated identical items on one
   invoice, or source artifacts?
7. How should customer identifiers be normalized without changing their meaning,
   and how much activity lacks an identifier?
8. What currency, tax treatment, timezone, and day-boundary rules apply?
9. Is the first observed period sufficiently complete for acquisition cohorts, or
   should early customers be treated as left-censored?
10. What snapshot cadence and history window best match customer purchasing
    behavior without producing redundant training rows?
11. How many accounts can the customer team investigate per review cycle? Phase E
    evaluated 10%, 20%, 100, and 500 per month as fixed scenarios, not a
    confirmed staffing limit.
12. Should customer concentration use gross positive sales, signed transaction
    amount, or both as separately named measures?
