# Verification Report — Round 2

Date: 2026-12-16. Round-1 report: `verification/VERIFICATION_REPORT.md`.

**Test suite:** `python -m pytest -q` → **41 passed**, run 3 times in a row in the dev environment.
Clean venv built only from `requirements.txt` (numpy 2.5.5, LightGBM 4.7.0, scikit-learn 1.7.2,
Streamlit 1.68, no torch): **40 passed, 1 skipped** (the torch-parity test).

Labels: VERIFIED / PARTIAL / FAILED / NOT VERIFIED.

## Claim-to-evidence register
| # | Claim | Evidence | Status |
|---|---|---|---|
| V1 | Deployed model trained only on DS1 + svdb (100 patients); no DS2 or INCART patient | `test_deployed_model_never_saw_benchmark_patients` (predictor.json records) | VERIFIED |
| V2 | INCART reserved before round-2 development; no INCART label read before the freeze | DECISION_LOG entry precedes all round-2 results. Before the freeze only `.hea` files were read (fs, length, lead names). Model commit `67d26fd` precedes `final_r2_incart.json` | VERIFIED (process; relies on the log and commit order) |
| V3 | No round-2 decision used DS2 | `experiments_r2.py`, `ensemble_r2.py`, `train_final_r2.py`, `train_af.py` load DS1 + svdb + afdb only (code read). DS2 rhythm labels were cached in `pool_mitdb.npz` but used only by `final_eval_r2` | VERIFIED |
| V4 | Patient-level splitting in dev CV | GroupKFold on record ids (svdb and DS1 ids disjoint ranges). svdb records are assumed to be distinct patients (PhysioNet does not state otherwise) | VERIFIED / assumption noted |
| V5 | Deployed configs are the frozen rule's pick | `test_deployed_configs_are_the_ones_the_frozen_rule_selects` recomputes the rule from cv_r2.json | VERIFIED |
| V6 | Served model = validated model | `train_final_r2.py` asserts reloaded Predictor == in-memory model (max abs diff < 1e-5) on records 101, 865, 230, and served p_af == training p_af. `test_deployed_settings_match_validated_configs` | VERIFIED |
| V7 | Train/serve feature parity for rhythm features | `test_serving_rhythm_features_equal_training_recomputation` | VERIFIED |
| V8 | AF model inputs carry no absolute rate | `test_af_model_inputs_are_scale_free` (exact on a 1/180 s grid) | VERIFIED |
| V9 | NumPy CNN equals torch CNN | round-1 parity test (torch env) + the V6 assertion on the deployed CNN | VERIFIED |
| V10 | Threshold behaviour monotone | `test_threshold_is_monotone` | VERIFIED |
| V11 | Long recordings | `test_long_recording_is_fast_and_valid` (30 min < 30 s, probabilities sum to 1). Measured 2.5 s, 156 MB Python peak | VERIFIED |
| V12 | Corrupt / missing / flat / noisy / spiky input | test_io (bad inputs → readable errors), flat, noise and impulse-spike warning tests | VERIFIED |
| V13 | WFDB upload incl. 12-lead → lead II | `test_wfdb_upload_prefers_lead_ii_and_reads_annotations` | VERIFIED |
| V14 | Streamlit integration | `test_app_runs_headless_with_demo` (AppTest: no exception, metrics shown, disclaimer present). Browser check below | VERIFIED |
| V15 | Reproducibility of training | Clean venv with newer library versions: AF model metrics identical to 16 digits; R6 dev-CV seed 0 reproduced (max prob diff 3e-8, identical metrics). CNN retraining needs torch and was not repeated in the clean env | PARTIAL (CNN not re-run) |
| V16 | Models load after a Windows git checkout | **Bug found here:** autocrlf rewrote `af_lgbm.txt` with CRLF and LightGBM failed (tree byte offsets). Fixed: newline-independent loader, LF-only save, `.gitattributes eol=lf`. Regression test `test_models_load_after_crlf_checkout` | VERIFIED after fix |
| V17 | S recall ≥ 75.9 % (P2) | INCART 95.2 % (CI 86–98 %); DS2 23.4 % (CI 7–93 %) | **PASS on fresh benchmark, FAILED on DS2** |
| V18 | Review capture ≥ 90 % (S3) | INCART 98.5 % at 22.9 % load; DS2 76.3 % at 28.7 % load | **PASS on INCART, FAILED on DS2** |
| V19 | V recall preserved | INCART 89.3 % (round 1 91.6 %), DS2 95.7 % (93.7 %) | VERIFIED (small INCART drop, CIs overlap) |
| V20 | Macro-F1 improved; beats both baselines | INCART 77.5 vs 70.6 / 64.0 / 56.0; DS2 68.4 vs 64.7 / 63.5 / 56.4 | VERIFIED |
| V21 | Calibration preserved | DS2 ECE 0.020 → 0.076; INCART 0.037 → 0.053 | **FAILED (regression)** |
| V22 | Noise robustness | V recall at ma 0 dB 96.1 % (round 1 81.1 %); detector +P unchanged (83.9 %) | VERIFIED |

## Metric definitions (checked in code)
- **Review capture** = share of S+V+F beats with pred ≠ N or confidence < τ (`final_eval_r2.triage`).
  `planning/SUCCESS_CRITERIA.md` S3 says "S+V", while the code (round 1 and 2) counts S+V+F. F is
  under 1 % of abnormal beats, so the difference is ≤ 0.6 points; the code's definition is used
  throughout.
- **Bootstrap CIs** resample records. INCART records are not independent (75 records from 32
  patients; the mapping is not in the headers), so its CIs are too narrow.

## Browser check
The app was checked in the built-in browser at desktop width and at 375 × 812. Results are in
`project_memory/RELEASE_STATUS.md`.
