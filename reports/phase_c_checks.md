# Phase C verification

Passed: 33; failed: 0.

- PASS — 25 canonical posting months: 25
- PASS — only December 2011 is partial: ['2011-12-01']
- PASS — December 2010 is complete: 2010-12-01
- PASS — partial months have no ordinary growth comparisons: December 2011 growth fields blank
- PASS — first-month MoM and first-year YoY absent: unobserved comparison periods blank
- PASS — monthly totals equal Phase B gross, credits, net and invoice count: gross=19700954.457; credits=719692.94; net=18981261.517; invoices=39516
- PASS — each month reconciles gross, credit and net: 25 monthly identities
- PASS — identified plus unidentified gross equals all gross: 25 monthly identities
- PASS — missing-ID gross equals Phase B: all posting months
- PASS — identified purchase identity: 25 monthly products; numeric division precision tolerance £0.000001
- PASS — identified invoices do not exceed all purchase invoices: same monthly purchase populations
- PASS — one stable denominator per cohort: 25 monthly cohorts
- PASS — one matrix row per cohort and month index: 625
- PASS — cohort members sum to Phase B identified customers: 5,852 identified customers
- PASS — activity within original cohort size: all fully observable cells
- PASS — fully observable cohort cells have numeric activity, including possible zeroes: no fully observable cell is silently blank; this dataset has no zero-activity complete cells
- PASS — future and partial cohort cells are blank: unobserved cells carry no result
- PASS — cohort month zero is all members where complete: first observed purchase counts as activity
- PASS — earliest cohort marked left-censored: December 2009
- PASS — partial acquisition month marked: December 2011
- PASS — repeat cohorts reconcile to first-observed cohorts: 25 cohort denominators
- PASS — repeat follow-up partitions every cohort: eligible plus ineligible = original cohort
- PASS — repeat share uses only complete follow-up: eligible cohort denominator
- PASS — concentration covers complete months only: 24
- PASS — concentration join preserves gross amounts: 24 months; no ranking join multiplication
- PASS — matched-period concentration reconciles: 2010 and 2011 January–November
- PASS — account review uses 2011-12-01 cutoff and unique identified accounts: 50 displayed candidates
- PASS — account-review rule holds: historical >=2, preceding >=2, recent <= half
- PASS — account-review full candidate count is consistent: 50 displayed rows; 350 total candidates
- PASS — canonical date bounds: 2009-12-01 07:45:00 through 2011-12-09 12:50:00
- PASS — purchase history has one row per customer and invoice: 36594 history rows; 5852 customers
- PASS — 60-day eligibility independently matches first-purchase timestamps: all 25 cohorts; inclusive 60-day end <= final observed timestamp
- PASS — cohort membership unique in governed customer summary: one row per identified customer
