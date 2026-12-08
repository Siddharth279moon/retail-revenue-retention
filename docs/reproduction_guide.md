# Review or reproduce the project locally

This project uses Python, PostgreSQL, and Power BI Desktop on Windows. The official UCI workbook and large derived row-level files are intentionally absent from version control. Run commands from the project root. The saved historical test is a fixed evaluation; rebuilding inputs is a **reproduction**, not a new independent test.

## A. Review the saved work without a database

Read the [business findings](../reports/business_findings.md), [stakeholder memo](../reports/stakeholder_memo.md), [historical-test findings](../reports/phase_e2_findings.md), and [model card](../reports/phase_e2_model_card.md). Small SQL-derived tables and figures are in `reports/tables/` and `reports/figures/`. The [metric dictionary](metric_definitions.md), [source-selection record](source_selection.md), [feature dictionary](feature_dictionary.md), and `sql/` files show how figures were defined. The [Power BI project](../dashboard/Retail%20Revenue%20%26%20Retention%20Intelligence.pbip), M, DAX, and PBIR source can be inspected without publishing or signing in. Its local CSV cache is ignored; data refresh requires path B and the dashboard export. Final rendered-page verification is still pending in [Phase F3](../reports/phase_f_visual_verification.md).

The saved Phase E2 result is not rerun by reading these files. Source manifest hashes and verification reports provide lineage, but this review path does not independently reproduce the source-to-database pipeline.

## B. Reproduce from the official source in an isolated run directory

Use a **separate copy of this project** for reproduction so the first historical-test artifacts and reports in the original directory remain untouched. Label all newly generated artifacts as reproduction outputs. The commands below assume a new Windows PowerShell session in that copy, Python compatible with the resolved Python 3.13.7 lock file, and a local PostgreSQL server with `psql` available. The server can be installed in any location and use any free local port. No project command depends on the current machine's PostgreSQL binary path or port.

### 1. Python and local database

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

Create a local PostgreSQL database and non-superuser project login using the [portable Windows setup steps](postgresql_windows.md). Copy `.env.example` to `.env` and set `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` for **your** local server. Keep `.env` out of Git and never paste credentials into commands or documentation. If `psql` is not on PATH, use your installation's `bin` directory or its full executable path. The one-off `src/setup_local_postgres.py` helper is only for the specific project-local binary layout under `.local/`; a standard PostgreSQL installation does not need it.

### 2. Download and audit the original workbook

The source is Daqing Chen's [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); cite Chen (2012), DOI `10.24432/C5CG6D`. The downloader obtains the official ZIP and preserves both ZIP and workbook unchanged under ignored `data/raw/`. It verifies file hashes recorded in `docs/source_manifest.json` and refuses to silently replace different bytes.

```powershell
.\.venv\Scripts\python.exe src\download_data.py
.\.venv\Scripts\python.exe src\audit_workbook.py
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Check the [source manifest](source_manifest.json) and [quality audit](../reports/data_quality_audit.md). The canonical sheet rule is documented in [source selection](source_selection.md).

### 3. Load raw rows and build SQL models

With PostgreSQL running and `.env` configured:

```powershell
.\.venv\Scripts\python.exe src\load_raw.py
.\.venv\Scripts\python.exe src\verify_raw.py
.\.venv\Scripts\python.exe src\build_sql_models.py
.\.venv\Scripts\python.exe src\verify_phase_b.py
```

`load_raw.py` keeps source values and lineage in `raw`; `build_sql_models.py` applies the canonical overlap policy and classified models from `sql/transformations/`. See the [SQL model guide](sql_models.md). The verifier reports source-to-model reconciliation. These commands write only to the configured local database and the reproduction copy's reports.

### 4. Business analysis and point-in-time snapshots

```powershell
.\.venv\Scripts\python.exe src\run_phase_c.py
.\.venv\Scripts\python.exe src\verify_phase_c.py
.\.venv\Scripts\python.exe src\plot_phase_c.py
.\.venv\Scripts\python.exe src\build_phase_d.py
.\.venv\Scripts\python.exe src\verify_phase_d.py
```

Phase C runs the seven `sql/analysis/` queries and creates small tables and figures. Phase D runs `sql/prediction/` to create customer-month snapshots with features before each scoring cutoff and outcomes in a separate future window. The row-level export remains ignored under `data/processed/`. See the [analysis](analysis_runbook.md) and [snapshot](phase_d_runbook.md) runbooks for grains, dates, and output checks.

### 5. Model development and preserved historical-test behavior

The frozen [E1 plan](../config/phase_e1_evaluation_v1.json) specifies training/validation selection. In the **isolated reproduction copy only**, run:

```powershell
.\.venv\Scripts\python.exe src\run_phase_e1.py
.\.venv\Scripts\python.exe src\verify_phase_e1.py
```

Do not invoke `src/run_phase_e2.py` in its default initial-evaluation mode against the preserved project. The first E2 test, manifest, model fingerprint, and metrics are already fixed. To check the existing saved result without predicting again, use:

```powershell
.\.venv\Scripts\python.exe src\verify_phase_e2.py
```

If the isolated copy reproduces the required source, split, E1 selection, and model fingerprints, `src/run_phase_e2.py --reproduce` writes a **separately labeled, timestamped reproduction** under `reports/phase_e2_reproductions/` and ignored `data/processed/phase_e2/reproductions/`. It does not replace the first test. Stop and report a fingerprint mismatch rather than changing the frozen contract to make a run pass. See the [E1](phase_e1_runbook.md) and [E2](phase_e2_runbook.md) runbooks.

### 6. Dashboard export and local opening

With the governed SQL models and frozen E2 outputs present:

```powershell
.\.venv\Scripts\python.exe src\export_dashboard.py --output-dir data/processed/dashboard
.\.venv\Scripts\python.exe src\verify_dashboard_report.py
```

The exporter writes 13 local CSVs and an export manifest; it uses `.env` for PostgreSQL. The [dashboard data dictionary](dashboard_data_dictionary.md) gives grains, keys, sources, and date meanings. In Power BI Desktop, open the PBIP from `dashboard/`, set the `ExportFolder` Power Query parameter to the **absolute path of your copy's** `data/processed/dashboard`, refresh, and save locally. The PBIP's current parameter value is a convenience for the original machine, not a portable database connection or credential. The report imports local CSVs and does not publish to the cloud. Follow the [visual verification record](../reports/phase_f_visual_verification.md) before claiming the rendered dashboard is complete.

## What has and has not been independently reproduced

This machine completed and checked the saved source load, SQL models, Phase C analysis, Phase D snapshots, E1 comparison, and the one E2 historical test. The export reconciliation passed 34 checks and the PBIR/CSV source validation passed 25 checks. A **fresh setup on another machine has not been independently run**. Final Power BI page rendering and slicer interactions have not been verified; no dashboard screenshots exist. The commands above are documented from the project runbooks and source, not a claim that a clean-machine dry run was performed for this Phase G documentation pass.
