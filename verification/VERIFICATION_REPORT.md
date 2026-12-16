# Verification Report

Date: 2026-12-16. Test suite: `python -m pytest -q` → **29 passed** (unit, IO, numpy-vs-torch
parity, end-to-end pipeline, signal-quality regressions). Status labels: VERIFIED / PARTIAL /
NOT VERIFIED / FAILED / BLOCKED.

## Claim-to-evidence register
| # | Claim | Evidence | Status |
|---|---|---|---|
| C1 | Train and test patients are disjoint (DS1 ∩ DS2 = ∅, paced excluded) | `test_split_is_patient_disjoint_and_complete`; `assert` in evaluate.py; trap_demo `patients_in_both: 0` | VERIFIED |
| C2 | Beat counts match the literature split | DS1 45866/944/3788/415/8, DS2 44259/1837/3221/388/7 = Huang 2014 table | VERIFIED |
| C3 | Classifier selection never used DS2 | experiments.py loads DS1 only; selection rule frozen before CNN results (DECISION_LOG) | VERIFIED (with caveat C14) |
| C4 | The random-split trap inflates results | trap_demo.json: S recall 0.95 vs 0.11, accuracy 0.993 vs 0.936 | VERIFIED |
| C5 | V recall ≥ 77.7 % on DS2 (P1) | 93.7 %, patient-bootstrap CI 86–97 % | VERIFIED — PASS |
| C6 | S recall ≥ 75.9 % on DS2 (P2) | 20.8 %, CI 9–87 % | **FAILED** |
| C7 | Model beats both baselines on macro-F1 (P3) | DS2 0.647 vs 0.526 / 0.562; svdb 0.747 vs 0.552 / 0.516 | VERIFIED — PASS (CIs overlap B2 on DS2: 0.60–0.69 vs 0.45–0.67) |
| C8 | Per-class P/R, confusion matrix, ECE, reliability diagram produced (P4) | results/ds2_eval.json, figures/ | VERIFIED |
| C9 | Temperature scaling lowers ECE (S1) | DS1 OOF 0.0231 → 0.0221; DS2 0.0193 → 0.0196 (T = 0.99, no-op) | PARTIAL — ensemble already calibrated; scaling neither helped nor hurt on DS2 |
| C10 | Detector Se ≥ 99 %, +P ≥ 99 % on DS2 (S2) | 99.91 % / 99.02 % | VERIFIED — PASS (+P fix was DS2-informed, see C14) |
| C11 | Review flag catches ≥ 90 % abnormal beats on DS2 (S3) | 72.0 % (V 99.6 %, S 28.0 %); svdb 87.5 % | **FAILED** |
| C12 | Noise robustness curve reported (S4) | noise_eval.json, figures/noise.png | VERIFIED |
| C13 | Numpy CNN equals torch CNN | max abs diff 5e-7 on 5k beats; `test_numpy_forward_matches_torch` | VERIFIED |
| C14 | "The system never saw DS2 before final evaluation" | Trap demo and detector +P fix looked at DS2 | NOT CLAIMED — documented in DECISION_LOG / ADVERSARIAL_REVIEW F6 |
| C15 | App handles bad input gracefully (F4) | test_io (empty, non-numeric, flat, too short, bad fs, NaN gaps, `;` separator); noise-only input test | VERIFIED (unit level); WFDB upload path tested only manually via code review — PARTIAL |
| C16 | Predictions invariant to units / DC offset / 250 Hz input | test_invariant_to_units_and_offset, test_resampled_input_still_works | VERIFIED |
| C17 | Disclaimer on every page, model card page (F5, F6) | app.py renders disclaimer above tabs; Limitations tab renders MODEL_CARD.md | VERIFIED (browser check) |
| C18 | Usable at 375 px (F7) | Browser pane mobile emulation 375×812: inputs, metrics, plot, table usable | VERIFIED (emulated, not a real phone) |
| C19 | Cold start < 60 s (F8) | Local: import + model load 7.4 s, 60 s demo 0.17 s, 30-min record 2.2 s; no torch at runtime | PARTIAL — hosted cold start not measurable until deployed |
| C20 | Live public URL | requires the author's hosting account | **BLOCKED** |
| C21 | Generalises to another database | svdb (78 patients): S 0.66/0.40, V 0.83/0.77, ECE 0.008 | VERIFIED (one external DB, different lead) |
| C22 | Noise warning fires on heavy noise / dropout, silent on clean demos | 3 regression tests | VERIFIED |

## Not verified / known gaps
- Real wearable data (different leads, sampling, filtering): not tested.
- Per-class calibration (only top-label ECE measured).
- WFDB upload through the UI (code path shared with tests' wfdb loader, but no UI test).
- Hosted performance on a phone over mobile network: BLOCKED until deployment.
