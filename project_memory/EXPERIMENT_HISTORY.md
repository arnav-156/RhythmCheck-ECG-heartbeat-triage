# Experiment History

Environment: Windows 11, Python 3.13.5, numpy 2.3.4, scikit-learn 1.7.2, lightgbm 4.6.0,
torch 2.10.0+cpu, wfdb 6.3.0, 12 logical CPUs, no CUDA. Data: MIT-BIH via scripts/download_data.py.

## Protocol for E1–E6 (model selection)
DS1 only (22 records, 51,021 beats). `GroupKFold(n_splits=5, shuffle=True, random_state=seed)`
with groups = record → pooled out-of-fold (OOF) predictions; seeds 0,1,2 (CNN: 0,1). Metrics
mean ± std over seeds. Cross-fitted temperature: T for fold k fit on the other folds' OOF.
Raw OOF probabilities: `results/oof/<config>.npy` (seeds × beats × 5). Table: `results/cv_results.json`.
Configs: `scripts/experiments.py::CONFIGS`. Reproduce: `python -m scripts.experiments <CONFIG>`.

## E-det — QRS detector (DS1 selection)
| Variant | DS1 Se | DS1 +P |
|---|---|---|
| squared energy, 5–15 Hz, 0.3·P98 (v1) | 0.9906 | 0.9910 |
| squared, 0.15 | 0.9975 | 0.9876 |
| abs, 0.3 | 0.9991 | 0.9786 |
| abs, 5–20 Hz, 0.3 | 0.9995 | 0.9819 |
| abs, 5–20 Hz, 0.3 + T-wave rejection (**selected**, v2) | 0.9990 | 0.9861 |
| wfdb XQRS | 0.9870 | 0.9872 |
| v2 + peak-level check (v3, after DS2 observation) | 0.9989 | 0.9862 |
DS2 (reported, not tuned): v1 0.9907/0.9982 → v2 0.9991/0.9871 → v3 0.9991/0.9902.

## E1–E6 results (DS1 grouped CV, mean over seeds) — see results/cv_results.json for ± std
CV_TABLE_PLACEHOLDER

## Hypothesis outcomes
- H-D (record-normalised features help): **accepted**. LR S 0.46→0.56, V 0.47→0.54; LGBM V 0.82→0.91.
- E6 imbalance (LGBM-all): none S 0.22 / sqrt 0.24 / balanced 0.32 → **balanced weighting kept**.
- H-S1/S2 (scale-free features + strong regularisation help S on new patients): **accepted**
  (LGBM S 0.32 → 0.56) with V precision cost (0.79 → 0.76).
- H-S5 (rr_irreg): small positive, within seed noise (+0.03 S, σ≈0.06) → **kept, weak evidence**.
- E7 calibration: temperature reduces ECE for LGBM (0.038→0.006) but **worsens** it for
  class-weighted LR (0.077→0.120): T learned on some patients transfers poorly to others.
