# Phase D dataset audit

First-of-month scoring; eligible purchase in [t − 90 days, t); outcome purchase in [t, t + 60 days).
The March 2010 proposal was excluded because its lookback starts before the first observed source timestamp.

| Split | Scoring date | Lookback start | Outcome end (exclusive) | Rows / eligible customers | Gap unavailable | Zero products | Other missing | Repeat count | Repeat rate |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| train | 2010-04-01 | 2010-01-01 | 2010-05-31 | 1,783 | 833 | 0 | 0 | 903 | 50.64% |
| train | 2010-05-01 | 2010-01-31 | 2010-06-30 | 1,954 | 815 | 0 | 0 | 957 | 48.98% |
| train | 2010-06-01 | 2010-03-03 | 2010-07-31 | 2,017 | 698 | 0 | 0 | 950 | 47.10% |
| train | 2010-07-01 | 2010-04-02 | 2010-08-30 | 2,016 | 615 | 0 | 0 | 925 | 45.88% |
| train | 2010-08-01 | 2010-05-03 | 2010-09-30 | 1,996 | 520 | 0 | 0 | 996 | 49.90% |
| train | 2010-09-01 | 2010-06-03 | 2010-10-31 | 1,928 | 439 | 0 | 0 | 1,086 | 56.33% |
| train | 2010-10-01 | 2010-07-03 | 2010-11-30 | 2,026 | 435 | 0 | 0 | 1,175 | 58.00% |
| train | 2010-11-01 | 2010-08-03 | 2010-12-31 | 2,486 | 583 | 0 | 0 | 1,202 | 48.35% |
| train | 2010-12-01 | 2010-09-02 | 2011-01-30 | 2,866 | 654 | 0 | 0 | 980 | 34.19% |
| train | 2011-01-01 | 2010-10-03 | 2011-03-02 | 2,645 | 528 | 0 | 0 | 873 | 33.01% |
| train | 2011-02-01 | 2010-11-03 | 2011-04-02 | 2,181 | 335 | 0 | 0 | 841 | 38.56% |
| train | 2011-03-01 | 2010-12-01 | 2011-04-30 | 1,680 | 234 | 0 | 0 | 773 | 46.01% |
| validation | 2011-05-01 | 2011-01-31 | 2011-06-30 | 1,889 | 326 | 0 | 0 | 954 | 50.50% |
| validation | 2011-06-01 | 2011-03-03 | 2011-07-31 | 1,957 | 281 | 0 | 0 | 946 | 48.34% |
| test | 2011-08-01 | 2011-05-03 | 2011-09-30 | 2,019 | 222 | 0 | 0 | 1,036 | 51.31% |
| test | 2011-09-01 | 2011-06-03 | 2011-10-31 | 1,919 | 220 | 0 | 0 | 1,071 | 55.81% |
| test | 2011-10-01 | 2011-07-03 | 2011-11-30 | 2,145 | 288 | 0 | 0 | 1,270 | 59.21% |

## Split totals

| Split | Snapshot rows | Distinct customers | Gap unavailable | Zero products | Repeat count | Repeat rate |
|---|---:|---:|---:|---:|---:|---:|
| train | 25,578 | 4,407 | 6,689 | 0 | 11,661 | 45.59% |
| validation | 3,846 | 2,256 | 607 | 0 | 1,900 | 49.40% |
| test | 6,083 | 2,739 | 730 | 0 | 3,377 | 55.52% |

## Customers appearing in both splits

- test and train: 1,968 customers
- test and validation: 1,680 customers
- train and validation: 1,855 customers

The same customer can have several monthly snapshots. Adjacent 60-day outcome windows within a split may overlap, so rows are dependent. The historical test is reserved for later model comparison, but Phase C already examined aggregate patterns across these dates. It is not a completely unseen dataset or prospective validation.

## Verification

Passed: 27; failed: 0.

- PASS — configured schedule has 12 train, 2 validation, 3 test months: coverage adjustment removed only March 2010
- PASS — frozen split dates retain the coverage-based schedule: train April 2010–March 2011; validation May/June 2011; test August–October 2011
- PASS — local export matches recorded fingerprint: 123051237778e7e09bccf20014bc89b838bc6c04e5206a15802161e00ea52e35
- PASS — manifest input fingerprints match files: source policy, config, dictionary, and SQL
- PASS — every selected scoring window is observed: source 2009-12-01 07:45:00 through 2011-12-09 12:50:00
- PASS — train and validation labels mature before next split: last train end 2011-04-30; first validation 2011-05-01; last validation end 2011-07-31; first test 2011-08-01
- PASS — database scoring dates equal frozen configuration: 17 first-of-month timestamps
- PASS — unique snapshot feature keys: violating rows: 0
- PASS — unique observed outcome keys: violating rows: 0
- PASS — unique split membership keys: violating rows: 0
- PASS — all three model layers have the same keys: violating rows: 0
- PASS — each snapshot is exactly 90-day purchase eligible: violating rows: 0
- PASS — no eligible customer snapshot is omitted: violating rows: 0
- PASS — feature source timestamps precede scoring: violating rows: 0
- PASS — outcomes lie in half-open 60-day window: violating rows: 0
- PASS — every outcome has complete follow-up: violating rows: 0
- PASS — purchase counts and amounts reconcile without joins: violating rows: 0
- PASS — outcome invoice counts reconcile independently: violating rows: 0
- PASS — feature window ordering and nonzero eligibility: violating rows: 0
- PASS — invoice source is unique and matches Phase B: violating rows: 0
- PASS — truncation reproduces selected historical features: 17 scoring months checked; mismatches: []
- PASS — half-open purchase boundary fixtures: 90-day feature invoices, feature amount, 60-day outcome invoices: (2, Decimal('3'), 2)
- PASS — isolated future mutation leaves historical features unchanged: before=(1, Decimal('7'), 0); after=(1, Decimal('7'), 1)
- PASS — isolated future mutation changes only an in-window outcome: before=0; inside=1; exclusive end=1
- PASS — future product and credit lines leave pre-score features unchanged: before=(1, Decimal('2')); after=(1, Decimal('2'))
- PASS — monthly eligible population equals snapshot rows: 17 scoring months
- PASS — manifest export count equals database snapshot count: 35507
