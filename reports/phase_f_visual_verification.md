# Phase F3 rendered-report verification

**Status: owner-confirmed; not independently inspected by the assistant.** On 2026-12-08, the project owner reported manually checking the existing [Power BI project](../dashboard/Retail%20Revenue%20%26%20Retention%20Intelligence.pbip) and confirmed that its pages and interactions are correct. No screenshot or page-by-page observed-value record was supplied. The detailed checks below remain marked **not inspected by the assistant**; the earlier computer-control failure and its evidence are retained for transparency.

## Owner confirmation

The owner explicitly confirmed the report pages and interactions after the PBIP was authored. This is a user-reported verification, not an assistant observation or a saved screenshot. The 34 export and 25 report-source checks remain separate machine-checked evidence. Do not cite the owner confirmation as proof of a particular displayed number unless a same-scope observation is recorded.

## Desktop access attempt

I reset the supported `node_repl` session, imported `@oai/sky` as directed by the computer-use skill, and called `sky.list_apps()` once. It returned:

> Computer Use native pipe is unavailable: failed to connect native pipe: The system cannot find the file specified. (os error 2)

The Power BI Desktop process was still running (PID 43488), but no targetable window could be obtained. I stopped there. The prior session had loaded the CSV model, shown all four page names, and rendered an initial gross-sales card. Those observations predate the latest cohort heatmap edit and do not verify the current pages. There are no dashboard screenshots under `reports/figures/dashboard/`.

## Evidence already available outside the rendered report

| Check | Status | Evidence |
| --- | --- | --- |
| Governed export reconciliation | Passed | [34/34 checks](phase_f_reconciliation.json), including monthly sales/credit signs, cohort denominators, and frozen review ranks. |
| PBIR and CSV source validation | Passed | [25/25 checks](phase_f_report_validation.json), including four page definitions, five business relationships, full-month and 10% filters, and the heatmap's uncolored null rule. |
| Current Power BI rendering and interaction | Not inspected | Native-pipe failure prevented a current window capture. |

The figures below are **reconciliation targets from local exports**, not values observed on the current Power BI canvas.

## Rendered checks still required

| Page and check | Intended filter scope / source target | Status | Observed in current report | Screenshot |
| --- | --- | --- | --- | --- |
| Sales: visual errors, clipping, labels, currency and chart readability | Default complete months, December 2009–November 2011 | Not inspected | None | None |
| Sales: gross, positive posted credits, net, invoices | Complete months: £19,085,461.19; £545,566.18; £18,539,895.01; 38,700 | Not inspected | None | None |
| Sales: ID coverage and relationship behavior | Identified £16,611,710.57 plus unidentified £2,473,750.62 equals gross; review selectors must not multiply sales | Not inspected | None | None |
| Sales: partial-period and date filtering | December 2010 included; partial December 2011 excluded by default. Full-source gross/credit/net are £19,700,954.46 / £719,692.94 / £18,981,261.52 | Not inspected | None | None |
| Retention: heatmap colors, matrix labels, blank cells | First-observed cohort by elapsed month; future and partial cells blank, complete no-purchase cells zero | Not inspected | None | None |
| Retention: original cohort denominators and 60-day summary | Original sizes from `cohort_sizes`; 2,064 / 5,492 = 37.58% on complete individual follow-up | Not inspected | None | None |
| Review: visual errors, historical labels, probability and currency formats | Historical August–October 2011; only pre-scoring attributes and estimated inactivity probability | Not inspected | None | None |
| Review: scoring-month single select | August, September, October 2011, one month at a time; August default | Not inspected | None | None |
| Review: 10% and 20% capacity, list rank and slots | 10% monthly slots 201/191/214; 20% slots 403/383/429; descending frozen score then customer ID ascending | Not inspected | None | None |
| Evaluation: visual errors, labels and formatting | All three scoring months, 10% page filter | Not inspected | None | None |
| Evaluation: equal-month and pooled precision | Equal-month selected 76.87%, recency 57.58%, unrounded difference +19.28 pp; pooled selected 76.90%, recency 57.59% | Not inspected | None | None |
| Evaluation: interval and probability cards under filters | Full three-month interval +14.13 to +24.23 pp; interval and probability-quality cards blank on month subsets | Not inspected | None | None |
| Cross-page interaction and no revenue multiplication | Review and evaluation selectors must not change transaction totals; cohort cells use original denominators | Not inspected | None | None |

## Manual completion checklist

1. Preserve any unsaved work in the open Power BI Desktop window. Close that copy only after saving, then reopen the PBIP to load the latest heatmap source. Refresh if prompted.
2. Inspect each page at a readable zoom. Record any broken visual, clipping, unexpected blank, color/format problem, and the values and filter settings in the table above. Compare with the local export reconciliation at the same scope.
3. Test the review month and 10%/20% capacity selectors; check account ranks and row counts. On evaluation, select a single month and confirm the full-test interval and probability cards go blank, then restore all three months. Check that no future outcome appears on the review page and sales totals do not change with review selections.
4. Save the corrected report. Capture one readable screenshot from each actual rendered page under `reports/figures/dashboard/`, add the paths and observed results above, and only then mark Phase F visually verified.

## Remaining defects or limitations

- The native desktop-control pipe is unavailable, so current visual and interaction defects are unknown.
- The latest cohort heatmap edit has not been observed after a Desktop reload.
- The Sales page source has a fixed complete-month page filter but no dedicated date slicer; test date changes through the filter pane if needed. Decide whether a date slicer would improve the final report after seeing the rendered page.
- No screenshots were captured. The existing PBIP and frozen model evaluation were not modified in this F3 attempt.
