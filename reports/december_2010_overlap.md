# December 2010 source overlap

This comparison uses the unchanged UCI workbook. It treats identical full source rows as a multiset: a row appearing three times in one sheet and twice in the other contributes two matched occurrences and one excess occurrence in the first sheet.

- Year 2009-2010: 22,523 rows, 22,202 distinct full row values, 2010-12-01 08:26:00 through 2010-12-09 20:01:00.
- Year 2010-2011: 42,481 rows, 41,981 distinct full row values, 2010-12-01 08:26:00 through 2010-12-23 17:41:00.
- Shared full row values: 22,202; matched occurrences: 22,523.
- Unmatched occurrences: 0 in the first sheet; 19,958 in the second.
- Row values found only in one sheet: 0 first; 19,779 second.
- First sheet fully contained in the second as a multiset: True.
- Apparent transaction keys with differing full row multisets: 0. The key is invoice, stock code, timestamp, and customer ID; differences can reflect extra occurrences or changes in other fields.

## Multiplicity by sheet

| Sheet | Copies of a full row | Distinct row values |
|---|---:|---:|
| Year 2009-2010 | 1 | 21,906 |
| Year 2009-2010 | 2 | 273 |
| Year 2009-2010 | 3 | 22 |
| Year 2009-2010 | 5 | 1 |
| Year 2010-2011 | 1 | 41,529 |
| Year 2010-2011 | 2 | 411 |
| Year 2010-2011 | 3 | 38 |
| Year 2010-2011 | 5 | 2 |
| Year 2010-2011 | 6 | 1 |

## Decision for the next phase

Keep both raw sheets intact. For a later canonical transaction view, prefer the second sheet for its complete December 2010 segment and exclude the first sheet's December 2010 occurrences from that view only after reconciling the full multiset. This is a proposed source-precedence rule, not a raw-data change.
