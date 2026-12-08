# Retail Revenue & Retention Intelligence

**Business question.** How did merchandise purchasing, repeat activity, posted credits, and dependence on large customers change, and which accounts should a capacity-limited customer team investigate? This local portfolio project uses [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) to answer those questions from transaction history. It does not claim that contacting a ranked account improves retention.

## What was built

A Python ingestion and audit pipeline preserves the official workbook and loads every source row with lineage into PostgreSQL. SQL selects a canonical record population, classifies purchases and credits, builds reconciled sales and customer models, and produces cohort and concentration analysis. Point-in-time customer snapshots feed a CPU logistic model selected on chronological validation and evaluated once on a reserved historical test. A four-page [Power BI project](dashboard/Retail%20Revenue%20%26%20Retention%20Intelligence.pbip) imports governed local exports. The project owner reports manually checking its pages and interactions; I have not independently inspected the final rendering.

## Measured findings

- In matched January–November 2010 and 2011 windows, gross merchandise purchases rose **2.89%**, posted merchandise credit magnitude rose **29.62%**, and net merchandise sales rose **2.19%**. Credits post when observed and may relate to earlier purchases.
- Identified-customer purchase value was nearly flat (**−0.03%**), while purchase invoices per active identified customer fell **3.73%**. Identified coverage of gross purchases fell from **89.04% to 86.51%**.
- The top 1% of identified purchasing customers represented **28.18%** of identified gross purchases in the 2010 matched window and **30.92%** in 2011. This is concentration among identified customers, not all sales.
- Of **5,492** first-observed purchasers with complete individual 60-day follow-up, **2,064 (37.58%)** made another distinct eligible purchase invoice. First observed purchase does not prove acquisition.
- In the reserved August–October 2011 historical test, equal-month top-10% **inactivity review precision** was **76.87%** for the validation-selected logistic model versus **57.58%** for a recency rule: **+19.28 percentage points** from unrounded monthly values. This measures historical review prioritization, not generated revenue, reduced churn, or an outreach effect.

The [business findings](reports/business_findings.md), [historical-test findings](reports/phase_e2_findings.md), and [model card](reports/phase_e2_model_card.md) give the populations, SQL provenance, monthly counts, uncertainty, and limitations. The [stakeholder memo](reports/stakeholder_memo.md) separates observations from recommended investigations.

## Completion status

| Component | Status | Evidence or remaining gate |
| --- | --- | --- |
| Source audit, raw load, SQL models, and business analysis | Complete locally | [Source selection](docs/source_selection.md), [Phase B reconciliation](reports/phase_b_reconciliation.md), [business findings](reports/business_findings.md) |
| Point-in-time snapshots and chronological model evaluation | Complete locally | [Phase D audit](reports/phase_d_audit.md), [E2 checks](reports/phase_e2_checks.md) |
| Dashboard exports and report definitions | Authored; source checked | [Export reconciliation](reports/phase_f_reconciliation.md) passed 34 checks; [PBIR source validation](reports/phase_f_report_validation.json) passed 25 |
| Dashboard rendering and interactions | **Owner-confirmed** | The project owner reports checking all pages and interactions. No assistant inspection or dashboard screenshots; see [F3 record](reports/phase_f_visual_verification.md) |
| Clean-machine reproduction | Pending | Pinned dependencies and 12 unit tests passed in a second isolated environment on this machine; a fresh machine has not been checked |

## Decisions that protect interpretation

The raw workbook is kept unchanged. Its two sheets overlap in December 2010; a multiset audit supports using the second sheet for that month, selecting **1,044,848** canonical occurrences from **1,067,371** raw rows. Classification separates eligible purchases, supported posted merchandise credits, and unresolved or non-merchandise adjustments. Retailer-level gross purchases include eligible lines without customer IDs; identified-customer metrics cannot. Exact duplicate source occurrences remain under the documented policy, with a separate [sensitivity analysis](reports/duplicate_sensitivity.md).

Snapshot features use only transaction information available before each monthly scoring cutoff. A distinct future 60-day purchase window supplies labels in a separate table. Model selection used May–June 2011 validation; the selected training-fitted pipeline was evaluated once on August–October 2011 without retraining or recalibration. Recency provides a simple review baseline. The selected probabilities underpredicted the observed test repeat rate, and repeated customers, seasonality, missing IDs, and incomplete commercial context limit generalization. Invoice values are not cash collected, profit, or actual customer lifetime value.

## Review or reproduce

For a quick review, open the saved reports, SQL, [metric definitions](docs/metric_definitions.md), [model card](reports/phase_e2_model_card.md), and Power BI source definitions. No database is needed to read them. For a fresh local run, follow the two paths in the [reproduction guide](docs/reproduction_guide.md). It covers Python setup, PostgreSQL connection settings, the official UCI download and attribution, SQL, analysis, modeling, and dashboard refresh. Large source and row-level exports, credentials, the virtual environment, and Power BI caches stay local and ignored by Git.

The dashboard is a local PBIP, not a cloud-published report. To open it on another machine, set the Power Query `ExportFolder` parameter to that machine's absolute local export directory, then refresh in Desktop; see the [dashboard guide](dashboard/README.md). The [F3 record](reports/phase_f_visual_verification.md) distinguishes the owner's manual confirmation from unrecorded screenshot evidence. No dashboard screenshots or recording are claimed. No outreach experiment was performed.

**Source attribution:** Daqing Chen, *Online Retail II* (2012), UCI Machine Learning Repository, [DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
