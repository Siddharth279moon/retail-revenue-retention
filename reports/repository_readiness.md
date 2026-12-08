# Local repository-readiness review

Git commands now work. `git rev-parse` reports `C:/Projects/retail_revenue` as the root, and `C:\Projects` is not a Git repository. The current branch was an unborn `master` before the publication commit. No remote was configured at this review point.

Git found **252 eligible untracked files**, exactly matching the [proposed tracked-file list](proposed_tracked_files.txt). The list contains Python and SQL source, tests, plans, requirements, documentation, small measured reports and figures, and Power BI PBIP/PBIR/TMDL/M/DAX definitions. The eligible files total **1,942,410 bytes**; the largest is `reports/figures/03_identified_sales_factors.png` at **177,468 bytes**. None exceeds 1 MB.

`git check-ignore -v` confirmed representative exclusions for `.env`, virtual environments, `.local/` PostgreSQL files, raw downloads, processed row-level exports, reproduction outputs, and PBIX files. Power BI `.pbi/` caches are covered by the same ignore file. The actual `.env` was neither opened nor printed. `.env.example` has placeholders only.

A pattern scan of eligible text found no literal password, GitHub token, or private-key assignment. The local PostgreSQL setup helper generates a password but contains no hard-coded credential. The semantic model has a machine-specific `ExportFolder` parameter; the [dashboard guide](../dashboard/README.md) and [reproduction guide](../docs/reproduction_guide.md) explain how to change it on another machine. It is a data-folder path, not a credential. Pattern scans cannot prove the absence of every secret, so the staged files must also be reviewed before commit.

The project owner reports manually checking the four Power BI pages and interactions. The assistant did not inspect final rendering or capture screenshots. A second isolated Python environment on this machine installed the pinned lock file, passed `pip check`, and passed 12 unit tests. Full database and clean-machine reproduction remain unverified. The frozen historical evaluation was not rerun.
