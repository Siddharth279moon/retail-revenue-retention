# Canonical source selection

The active workbook is the one whose SHA-256 is `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. The canonical SQL names this fingerprint explicitly; the model runner checks that it matches the versioned source manifest and a completed raw load. Another workbook version in `raw.invoice_lines` cannot enter this view by accident.

The first sheet has 525,461 rows from 1 December 2009 through 9 December 2010. The second has 541,910 rows from 1 December 2010 through 9 December 2011. The [multiset comparison](../reports/december_2010_overlap.md) shows that all 22,523 first-sheet December 2010 occurrences are in the second sheet at matching multiplicity. The second sheet adds 19,958 December occurrences and continues to 23 December.

`core.canonical_source` therefore selects first-sheet rows with `invoice_date < 2010-12-01` and second-sheet rows with `invoice_date >= 2010-12-01`. This excludes exactly 22,523 source occurrences and leaves **1,044,848 canonical rows**. It retains each selected row's source-row ID, workbook fingerprint, sheet, Excel row number, and content fingerprint. It uses neither `DISTINCT` nor deletion. The raw table continues to hold all 1,067,371 rows.

This rule resolves the verified sheet overlap, not repeated identical lines within a sheet. It assumes the second sheet's December segment is the preferred source when the same occurrence is present in both. A later source release or different workbook fingerprint requires a new audit and an explicit rule update. The rule does not establish whether within-sheet repeated lines are mistakes.
