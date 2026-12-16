# Risk Register
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Patient leakage via split | low (designed out) | critical | record-level lists hard-coded; test asserts DS1 ∩ DS2 = ∅ |
| Tuning on DS2 | medium (temptation) | high | all selection in DS1 grouped CV; DS2 evaluated once per finalist, logged |
| SVEB metrics dominated by record 232 | certain | medium | per-record breakdown + record bootstrap CI |
| CNN training too slow on CPU | medium | medium | small net, few epochs; fall back to LGBM |
| Detector misses on noisy uploads | medium | high | report detector metrics, noise test, flag low-quality signal |
| Uploaded lead ≠ MLII / different fs | high | high | resample; model-card warning; polarity check |
| Free host sleeps / slow cold start | medium | medium | small deps (no torch at runtime if possible), README note |
| PhysioNet download flaky | observed | low | resumable downloader with retries |
| Overstated claims in README | medium | high | claim-to-evidence register in VERIFICATION_REPORT |
