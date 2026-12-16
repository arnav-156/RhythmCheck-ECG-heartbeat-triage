# Experiment Backlog (priority order = uncertainty removed per hour)
| ID | Question | Design | Status |
|---|---|---|---|
| E1 | Baselines B0/B1/B2 levels on DS1 grouped CV | 5-fold GroupKFold by record (repeated over seeds) | |
| E2 | LGBM vs linear on same features | same folds | |
| E3 | Record-normalised features help? | ablation ±D features, A and B | |
| E4 | CNN hybrid vs LGBM | same folds, 3 seeds | |
| E5 | Ensemble gain | average probs of best two | |
| E6 | Imbalance strategy: none vs class-weight vs balanced-sqrt | LGBM | |
| E7 | Calibration: temperature vs none | ECE on held-out folds | |
| E8 | End-to-end vs reference R-peaks | DS2 final model | |
| E9 | Noise robustness (bw, ma at 24/18/12/6/0 dB) | DS2 final model | |
| E10 | Triage threshold τ vs capture/review budget | DS1 OOF → DS2 | |
