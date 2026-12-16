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
