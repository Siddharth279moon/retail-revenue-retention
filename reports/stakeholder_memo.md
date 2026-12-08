# Stakeholder memo: purchasing and account review

**Scope.** The source covers 1 December 2009 through 9 December 2011. The comparison below uses complete, matched January–November 2010 and 2011 windows. December 2010 is complete under the canonical sheet rule; December 2011 is partial and excluded. Gross merchandise purchases include eligible sales without a customer ID. Customer-specific measures use identified purchases. Posted credit amounts are grouped by their posting date and can relate to older sales. Amounts are invoice-line values, not cash collected or profit.

## Observed business patterns

| Measure | Jan–Nov 2010 | Jan–Nov 2011 | Observation |
| --- | ---: | ---: | --- |
| Gross merchandise purchases | £8.628m | £8.878m | +2.89% |
| Posted merchandise credit magnitude | £0.221m | £0.287m | +29.62% |
| Net merchandise sales | £8.407m | £8.591m | +2.19% |
| Identified gross purchases | £7.683m | £7.680m | Nearly flat (−0.03%) |
| Invoices per active identified customer | 4.045 | 3.894 | −3.73% |
| Identified share of gross purchases | 89.04% | 86.51% | Lower ID coverage |
| Top 1% share of identified gross purchases | 28.18% | 30.92% | Greater concentration |

The missing-ID gross portion rose from £0.946m to £1.198m. There were 4,127 active identified customers in the 2010 window and 4,168 in 2011, while their purchase invoices fell from 16,695 to 16,232. Among 5,492 identified first-observed purchasers with complete individual 60-day follow-up, 2,064 (37.58%) made a later distinct eligible purchase invoice. “First observed” does not prove acquisition. [Business findings](business_findings.md) gives the queries, populations, and fuller limitations.

## Recommended investigations

1. Trace where customer IDs are lost or omitted at checkout and in invoice processing. Measure coverage by channel and month before interpreting customer trends as representative of all purchases.
2. Review the largest identified accounts by purchase cadence, account type, and dependency. Their larger share raises exposure to individual account changes, but wholesale size is not itself a problem and the data do not explain the increase.
3. Examine invoice frequency by established account segment. The aggregate frequency decline coexists with slightly more active IDs and larger average invoices; it does not identify a cause or prove weakening demand.
4. Audit large posted-credit months and original-invoice references. The faster growth in credits warrants classification and process review; posted credits are not an order-return rate and may reverse earlier-period purchases.

These are investigations, not claims that any one pattern caused another. The December 2011 descriptive review query found 350 identified accounts meeting a transparent decline rule and saved the first 50 for contextual manual inspection. It is not a churn diagnosis.

## Historical model evidence

The validation-selected logistic model used only pre-scoring customer attributes. In the reserved August–October 2011 historical test, its **equal-month top-10% inactivity precision was 76.87%**, compared with **57.58%** for a descending-recency rule, a **+19.28 percentage-point** difference calculated from unrounded monthly values. It led in all three months. This supports using the ranking as a **human review aid** under the evaluated capacity, with monitoring. It does not show that the raw score is an exact probability: mean predicted repeat was 51.61% against 55.52% observed. It does not establish permanent churn or an outreach effect. See the [E2 findings](phase_e2_findings.md) and [model card](phase_e2_model_card.md).

## Actions requiring future measurement

Before contacting accounts, confirm permissions, staff capacity, account context, and a consistent treatment. The [outreach experiment proposal](../docs/outreach_experiment_proposal.md) specifies customer-level randomization and a 60-day repeat-purchase outcome. Its illustrative five-point effect requires about 2,384 **unique** customers under stated assumptions; the three historical 10% lists held only 427 distinct customers across 606 monthly slots. An operational pilot may test delivery and data capture, but should not be presented as proof of improved retention. No outreach occurred in this dataset.
