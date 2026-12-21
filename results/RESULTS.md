**Project closed (2026-12-21).** Consolidated results across all rounds: `research/FINAL_PROJECT_CLOSURE_REPORT.md`, section 7.

## Newer rounds
Rounds 3 to 8 are reported in `experiments/INDEPENDENT_TEST_REPORT_R*.md` and `research/RESEARCH_REPORT_R*.md`. The deployed model since
round 5 is S2. Round 8, S2 on 69 new people (ltstdb): V recall 88.0 % (82.7–94.0), S recall 90.4 % (80.6–96.3).

---
## Round 2 (deployed model)
- **Development.** Patient-grouped CV over 100 development patients (MIT-BIH DS1 + svdb). The
  experiment table is in `experiments/EXPERIMENT_REPORT_R2.md`.
- **Largest single gain:** adding the 78 svdb patients to training raised S recall on held-out DS1
  patients from 51 % to 73 % (same model family).
- **Rhythm context and p(AF)** did not move S or AF false alarms when used as soft features.
- **Selected:** LightGBM (all features + rhythm + p_af) averaged with a CNN (RR/rhythm/p_af side
  inputs). T = 0.795, τ = 0.68.
- **Held-out evaluation, once.** See `final_r2_incart.json` (fresh benchmark) and `final_r2_ds2.json`
  (historical holdout):

| | INCART S rec/prec | INCART V rec/prec | INCART macro-F1 | DS2 S rec/prec | DS2 V rec/prec | DS2 macro-F1 |
|---|---|---|---|---|---|---|
| B1r | 57.2 / 5.4 | 58.6 / 91.6 | 56.0 | 24.7 / 11.7 | 51.7 / 82.4 | 56.4 |
| B2r | 93.8 / 13.5 | 68.0 / 92.9 | 64.0 | 34.4 / 15.8 | 72.0 / 94.7 | 63.5 |
| round 1 | 91.7 / 16.9 | 91.6 / 86.2 | 70.6 | 20.8 / 10.3 | 93.7 / 82.7 | 64.7 |
| **round 2** | **95.2 / 27.7** | 89.3 / 94.7 | **77.5** | 23.4 / 14.3 | **95.7 / 91.1** | **68.4** |

**Imbalance.** Balanced inverse-frequency weights (LightGBM, CNN). The CNN also uses all minority
beats plus 30 % of N beats.

**Regressions vs round 1:**
- ECE: DS2 0.020 → 0.076, INCART 0.037 → 0.053.
- F recall on DS2: 44 → 17 %.
- Review load on DS2: 18 → 29 %.

---
# Round 1 (DS1-trained model, kept for comparison)

### Model selection (patient-grouped 5-fold CV inside the 22 training patients)
| Config | S recall | S prec. | V recall | V prec. | macro-F1 |
|---|---|---|---|---|---|
| B1_lr_rr | 0.34 | 0.09 | 0.45 | 0.57 | 0.499 |
| B2_lr_rr_morph | 0.46 | 0.12 | 0.47 | 0.38 | 0.493 |
| A_lr_all | 0.56 | 0.12 | 0.54 | 0.59 | 0.557 |
| B_lgbm_all | 0.32 | 0.25 | 0.91 | 0.79 | 0.697 |
| B_lgbm_all_w0 | 0.22 | 0.28 | 0.89 | 0.79 | 0.684 |
| B_lgbm_all_w05 | 0.24 | 0.25 | 0.90 | 0.78 | 0.684 |
| B_lgbm_invariant_irreg_reg | 0.58 | 0.24 | 0.86 | 0.72 | 0.692 |
| C_cnn | 0.68 | 0.19 | 0.81 | 0.78 | 0.668 |
| C_cnn_norec | 0.55 | 0.13 | 0.70 | 0.64 | 0.580 |
| E_cnn+lgbm_inv_irreg_reg | 0.64 | 0.23 | 0.84 | 0.77 | 0.696 |

`_w0` / `_w05` = no / square-root class weights (default: balanced). `C_cnn_norec` = CNN
without record-normalised inputs. Selected: `E_cnn+lgbm_inv_irreg_reg`.

**Class imbalance**: balanced inverse-frequency weights in both models (S recall 0.22 → 0.32
vs. no weighting for LightGBM in CV). Weighting inflates rare-class probabilities, so calibration
was measured afterwards on unseen patients.

### External test: a different database (no retuning)
MIT-BIH Supraventricular Arrhythmia Database (svdb): 78 other patients, 128 Hz, unspecified lead,
184,582 beats of which 12,198 S — rich in exactly the class that failed on DS2.
Frozen model, same code (`python -m scripts.external_eval`).

| Model | S recall | S precision | V recall | V precision | macro-F1 (N,S,V) | ECE |
|---|---|---|---|---|---|---|
| B1 RR logistic regression | 25.4 | 35.3 | 69.9 | 39.4 | 55.2 | 0.278 |
| B2 linear RR + morphology | 31.2 | 24.0 | 80.0 | 31.0 | 51.6 | 0.071 |
| **RhythmCheck ensemble** | 66.0 | 39.8 | 83.4 | 77.2 | 74.7 | 0.008 |

Review flag on svdb: catches 87.5 % of abnormal beats (S 79 %) at a
19 % review load. Detector Se 99.90 %, +P 99.39 %.
So the DS2 S failure is concentrated in one atypical patient, not a total collapse — but S recall
(66 %) is still below the 75.9 % target.

### Robustness to real noise (stretch goal)
Real baseline-wander and muscle-artefact recordings (MIT-BIH Noise Stress Test DB) added to the
first 10 min of every DS2 record (`python -m scripts.noise_eval`).

| Condition | detector Se | detector +P | V recall | V precision | S recall | review load |
|---|---|---|---|---|---|---|
| clean | 99.9 | 99.4 | 93.1 | 92.6 | 18.3 | 14.9 |
| bw 24dB | 99.9 | 99.4 | 93.2 | 92.5 | 18.3 | 14.9 |
| bw 12dB | 99.9 | 99.4 | 93.1 | 92.8 | 17.9 | 14.9 |
| bw 6dB | 99.9 | 99.4 | 92.9 | 91.4 | 17.3 | 15.0 |
| bw 0dB | 99.9 | 99.4 | 92.6 | 90.8 | 17.9 | 15.3 |
| ma 24dB | 99.9 | 99.4 | 93.0 | 92.0 | 18.1 | 14.7 |
| ma 12dB | 99.9 | 99.0 | 92.3 | 92.0 | 18.1 | 15.1 |
| ma 6dB | 99.8 | 96.2 | 90.0 | 85.5 | 18.5 | 17.3 |
| ma 0dB | 99.8 | 83.9 | 81.1 | 57.0 | 16.4 | 26.9 |

Baseline wander is harmless even at 0 dB (the 0.5 Hz high-pass removes it). Muscle artefact
starts to hurt at 6 dB; at 0 dB the detector invents beats (+P 84 %) and V precision halves.
The app shows a noise warning when the signal-quality index exceeds the clean-data range.



### The trap, measured
Same LightGBM: random beat split → S recall 0.95, accuracy 0.993. Patient split → S recall 0.11,
accuracy 0.936.
