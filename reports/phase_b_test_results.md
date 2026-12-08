# Phase B verification results

- `src/build_sql_models.py`: four numbered SQL files applied and core views committed.
- `src/verify_phase_b.py`: 42 checks passed. The machine-readable checks are in `phase_b_checks.json`.
- The runner and verifier were executed a second time; the reconciliation, duplicate-sensitivity, and checks files had unchanged SHA-256 hashes.
- The Python unit suite passed 9 tests in the final Phase B run. Database reconciliation supplies the main Phase B verification.

The checks cover the active source fingerprint, first and second sheet boundaries, overlap subtraction, category row and amount partitions, classification precedence, invoice and monthly rollups, invoice and dimension keys, join cardinality, customer purchase history, missing-ID financial inclusion, and duplicate ranking. No raw rows were deleted or replaced.
