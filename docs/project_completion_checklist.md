# Project completion checklist

## Completed and supported by saved evidence

- [x] Official UCI workbook downloaded, hashed, audited, and preserved unchanged locally; all 1,067,371 source rows loaded with lineage.
- [x] December 2010 sheet overlap audited; 1,044,848 canonical occurrences selected under the documented rule.
- [x] PostgreSQL classification, sales, customer, cohort, and analysis SQL written and reconciled. Purchase, posted credit, unresolved, and missing-ID populations are distinct.
- [x] Point-in-time customer snapshots, feature and outcome separation, and chronological splits verified.
- [x] Validation-based model selection and the first reserved August–October 2011 historical-test evaluation completed and frozen. No Phase G retraining or recalibration occurred.
- [x] Dashboard CSV exports and four-page PBIP report definitions authored; 34 export and 25 source checks passed.
- [x] The project owner reports manually checking the Power BI pages and interactions on 2026-12-08. This is owner confirmation, not assistant visual inspection; no dashboard screenshots were supplied.
- [x] Business recommendations, outreach experiment **proposal**, interview guide, demo script, CV drafts, and two-path reproduction guide prepared.
- [x] A local Git repository initialized after confirming there was no parent repository.
- [x] Pinned dependencies installed in a second isolated environment on this machine; `pip check` and all 12 unit tests passed. This was a partial same-machine reproduction.

## Still to verify

- [ ] Assistant inspection and page-by-page displayed-value evidence remain unavailable. The owner's confirmation is recorded in the [F3 record](../reports/phase_f_visual_verification.md); screenshots are optional and none are claimed.
- [ ] Run the documented full pipeline on a separate clean machine or environment; the current documentation has not been independently dry-run there.

## Publication checks

- [x] Git reports 252 eligible files, exactly matching the proposed inventory. Representative credential, environment, raw-data, processed-data, and local binary paths are ignored.
- [x] Source attribution, relative links, report definitions, candidate sizes, credential patterns, and the exact staged set were reviewed. `git diff --cached --check` passed after trailing blank lines were fixed.
- [x] Describe the dashboard as owner-confirmed, without claiming assistant inspection or screenshots.
- [x] Created a truthful initial commit and published the reviewed content to the [public repository](https://github.com/Siddharth279moon/retail-revenue-retention) on `main` with a normal push. The remote tree contained the 252 intended files and no excluded local data, credentials, or caches.

The dashboard is owner-confirmed but not independently inspected by the assistant. Clean-machine reproduction remains outstanding. The historical ranking result does not demonstrate an outreach effect.

## Checks run in this Phase G pass

- The experiment's two-proportion formula recalculated to 1,191.693 per arm, rounded to 1,192, for the stated 23% versus 28% assumptions.
- Local saved verification files still report 34/34 dashboard export checks and 25/25 PBIR/source checks; these were read, not regenerated.
- Local link checks found no missing relative targets in the ten principal updated documents. All 252 paths in the proposed tracked-file inventory exist; `.env`, `.local/`, `.git/`, and `data/` are absent from that list, while `.env.example` is present.
- A pattern scan of proposed text files found no literal password or token-like assignment; it flagged the configurable Power BI export-folder path and reviewed the local password-generator source without printing values. See the [repository-readiness report](../reports/repository_readiness.md).
- After the command helper recovered, `git rev-parse` confirmed the project root and no parent repository; Git found 252 eligible untracked files and the intended ignore rules. No expensive pipeline or model phase was rerun.
- A second isolated Python environment installed the pinned lock file, passed `pip check`, and passed 12 unit tests. Database setup and a full clean-machine pipeline were not rerun.
- GitHub confirmed a public `main` branch, README and PBIP presence, and the intended source files. All 19 relative README links resolve to tracked files or directories. No dashboard screenshot is claimed.
