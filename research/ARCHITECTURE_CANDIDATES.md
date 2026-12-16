# Architecture Candidates

All candidates share the same outer pipeline, because the product requirements fix it:

```
signal (CSV/WFDB, any fs) → resample 360 Hz → band-pass 0.5–40 Hz → R-peak detection
   → per-beat window + RR features → classifier → calibrated probabilities
   → triage rule (flag if predicted ≠ N or confidence < τ) → waveform highlight
```
The candidates differ only in the **beat representation + classifier**, which is where the
evidence is uncertain.

## A. Linear model on engineered features (de Chazal-style)
- Features: RR_pre, RR_post, local mean RR (±10 beats), record mean RR, ratios RR_pre/local,
  RR_post/RR_pre; morphology: 0.6 s beat window downsampled to 30–50 points, QRS width proxy,
  R/S amplitudes, energy.
- Classifier: multinomial logistic regression, class-balanced weights.
- Pros: interpretable, tiny, fast, well-calibrated after temperature scaling. Cons: limited
  capacity for V morphology variants. Failure: S beats with normal RR.

## B. Gradient-boosted trees (LightGBM) on the same features
- Same features as A. Class weights. Pros: non-linear interactions (prematurity × morphology),
  robust, CPU-fast, ~100 KB model. Cons: trees overfit patient idiosyncrasies with 22 training
  patients; probabilities need calibration.

## C. Hybrid 1-D CNN (raw beat window + RR branch)
- Input: 0.7 s window (−0.25 s … +0.45 s around R, 252 samples) z-normalised; RR feature vector.
- Net: 3–4 conv blocks (Conv1d-BN-ReLU-MaxPool), global average pool, concat RR features, MLP head.
  ~30–60 k parameters. Weighted cross-entropy. Train on CPU (~100k beats, minutes per epoch).
- Pros: learns morphology. Cons: higher variance across seeds; heavier deployment (torch or ONNX).

## D. Record-normalised features (modifier applicable to A/B/C)
- For each record, compute the median beat template of the record (dominant morphology, almost
  always normal) and median RR. Add features: correlation and distance of each beat to the
  template, RR relative to record median. Requires no labels → legitimate at inference.
- Hypothesis: big gain for V (morphology deviation) and S (prematurity) on unseen patients.
- Risk: records dominated by ectopy (e.g. bigeminy) have a non-normal template; segments too
  short for a stable template.

## E. Ensemble (B + C averaged probabilities)
Only if B and C make different errors (checked by experiment).

## Baselines (required by brief: ≥2)
- **B0 majority**: predict N for everything (shows why accuracy is meaningless).
- **B1 RR-only logistic regression**: rhythm features only.
- **B2 de Chazal-style linear (candidate A)**: the classical published baseline.

## Decision matrix (weights reflect project priorities: minority recall under honest split first,
then deployability on a free CPU host, then calibration)

| Criterion (weight) | A linear | B LGBM | C CNN | E ensemble |
|---|---|---|---|---|
| Expected S/V recall, inter-patient (0.35) | 2 | 3 | 3 | 4 |
| Calibration / reliability (0.15) | 4 | 3 | 3 | 3 |
| Generalisation risk (0.15) | 4 | 3 | 2 | 3 |
| Deployability on free CPU host (0.15) | 5 | 5 | 3 | 3 |
| Interpretability for interview (0.10) | 5 | 4 | 2 | 2 |
| Implementation complexity (0.10) | 5 | 5 | 3 | 2 |
| **Weighted prior score** | **3.70** | **3.65** | **2.80** | **3.15** |

Scores are priors (1–5) from the literature in RESEARCH_REPORT §3–4: linear/SVM methods reach
~77 % SVEB Se; CNNs report higher VEB Se but with more variance. **Priors do not decide** — the
selection is made from the patient-grouped DS1 cross-validation experiments
(experiments/ARCHITECTURE_SELECTION_REPORT.md). DS2 is touched once per finalist, for reporting.
