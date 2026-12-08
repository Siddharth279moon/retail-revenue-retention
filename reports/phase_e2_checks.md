# Phase E2 verification

Passed: 16; failed: 0.

- PASS — initial run is preserved with frozen config: 2026-12-07T13:24:14.883218+00:00
- PASS — a second initial run refuses to overwrite first outputs: separate --reproduce destination is required
- PASS — all initial output fingerprints match run manifest: 8 output artifacts
- PASS — frozen model and export artifacts remain unchanged: E1 training-fitted pipelines and Phase D export
- PASS — E2 runner has no estimator or preprocessing fitting call: []
- PASS — saved probability class 1 means repeat purchase: inactivity probability = 1 − class-1 probability
- PASS — only the four predeclared comparisons were evaluated: no boosting or replacement candidate
- PASS — identical frozen test population and labels for each method: 6,083 unique customer-month keys
- PASS — all probability directions and ranges are valid: ranking rule has no invented probability
- PASS — recency scores and constant training probability are frozen: descending historical recency and E1 training rate
- PASS — constant baseline has no review ranking claim: probability-quality reference only
- PASS — per-month and probability metric arithmetic matches stored predictions: top-10/top-20/top-100/top-500, prevalence, recall, Brier, log loss
- PASS — calibration bins use the frozen equal-count procedure: 10 bins for fitted probabilities; one for constant
- PASS — monthly comparison and equal-month primary arithmetic reconcile: three equally weighted scoring months
- PASS — paired customer-cluster interval uses fixed E1 replicate count: all sampled customer-month rows remain clustered in reused E1 implementation
- PASS — no production or new fitted model artifact was created: only ignored row-level test predictions
