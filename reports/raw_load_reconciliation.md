# Raw PostgreSQL load reconciliation

Workbook SHA-256: `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. The source audit and database use the same full-row value equivalence, while database source-row identity also includes sheet and Excel position.

Connection verified: `retail_revenue` on `127.0.0.1/32`, server listen address `127.0.0.1`. This login has no superuser, database creation, or role creation privilege.

| Measure | Source audit | PostgreSQL |
|---|---:|---:|
| Year 2009-2010: rows | 525461 | 525461 |
| Year 2009-2010: missing customer IDs | 107927 | 107927 |
| Year 2009-2010: C-prefixed rows | 10206 | 10206 |
| Year 2009-2010: negative quantity rows | 12326 | 12326 |
| Year 2009-2010: negative quantity without C prefix | 2121 | 2121 |
| Year 2009-2010: within-sheet duplicate groups | 6418 | 6418 |
| Year 2009-2010: within-sheet excess duplicate rows | 6865 | 6865 |
| Year 2009-2010: provisional signed line amount | 9539484.634 | 9539484.634 |
| Year 2009-2010: earliest timestamp | 2009-12-01 07:45:00 | 2009-12-01 07:45:00 |
| Year 2009-2010: latest timestamp | 2010-12-09 20:01:00 | 2010-12-09 20:01:00 |
| Year 2010-2011: rows | 541910 | 541910 |
| Year 2010-2011: missing customer IDs | 135080 | 135080 |
| Year 2010-2011: C-prefixed rows | 9288 | 9288 |
| Year 2010-2011: negative quantity rows | 10624 | 10624 |
| Year 2010-2011: negative quantity without C prefix | 1336 | 1336 |
| Year 2010-2011: within-sheet duplicate groups | 4879 | 4879 |
| Year 2010-2011: within-sheet excess duplicate rows | 5268 | 5268 |
| Year 2010-2011: provisional signed line amount | 9747765.934 | 9747765.934 |
| Year 2010-2011: earliest timestamp | 2010-12-01 08:26:00 | 2010-12-01 08:26:00 |
| Year 2010-2011: latest timestamp | 2011-12-09 12:50:00 | 2011-12-09 12:50:00 |
| All source rows | 1067371 | 1067371 |
| Cross-sheet shared row groups | 22202 | 22202 |
| Cross-sheet matched occurrences | 22523 | 22523 |

All listed measures reconcile. Raw rows retain duplicate occurrences and source lineage; this report does not define cleaned sales.
