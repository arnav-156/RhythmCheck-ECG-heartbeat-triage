# Round-2 Experiment Report

**Protocol.**
- GroupKFold(5, shuffled, seeds 0–2) by patient over 100 development patients (22 MIT-BIH DS1 + 78 svdb).
- Pooled out-of-fold (OOF) metrics are reported per stratum:
  - **DS1**: 22 patients.
  - **svdb**: 78 patients.
  - **high-S**: 6 patients with ≥ 20 % S beats (svdb 822, 861, 865, 869, 881, 885).
  - **AF**: DS1 beats inside AFIB/AFL rhythm annotations.
- Temperature is cross-fitted.
- The selection rule was frozen in `planning/DECISION_LOG.md` before any result.
- DS2 and INCART were never loaded by `scripts/experiments_r2.py`.

Raw numbers: `results/cv_r2.json` (mean ± SD over 3 seeds); OOF arrays: `results/oof_r2/` (not in git).

All values are in %, except score and ECE.
- **score** = mean macro-F1(N,S,V) of the DS1 and svdb strata.
- **AF false-S** = non-S beats in AF that are called S.

| ID | Hypothesis | Model / features / training patients | DS1 S rec | svdb S rec | high-S S rec | S prec DS1/svdb | DS1 V rec | AF false-S | score | ECE | Decision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R0 | baseline (round-1 model family) | LGBM-reg, invariant+irreg, **DS1 only** | 51.1 | 60.8 | 25.8 | 26.3/47.7 | 89.1 | 19.5 | 0.708 ± 0.024 | 0.009 | reference |
| R1 | H1 data coverage | same, **DS1 + svdb** | 73.2 | 64.7 | 30.7 | 30.7/44.3 | 90.8 | 20.0 | 0.735 ± 0.003 | 0.011 | **accepted**: +22 pts DS1 S recall |
| R2 | H2 upper-quantile rhythm context | R1 + rhythm | 70.0 | 64.2 | 29.3 | 29.7/45.3 | 90.0 | 20.2 | 0.730 ± 0.006 | 0.012 | no gain |
| R3 | H3 AF probability | R1 + p_af | 77.4 | 64.4 | 30.1 | 30.0/44.2 | 90.4 | 20.2 | 0.733 ± 0.004 | 0.010 | no clear gain; AF false-S unchanged |
| R4 | H2 + H3 | R1 + rhythm + p_af | 71.5 | 64.3 | 29.3 | 30.3/45.0 | 90.1 | 19.9 | 0.731 ± 0.001 | 0.010 | no gain |
| R5 | less regularisation | LGBM (15 leaves) + rhythm + p_af | 70.0 | 63.6 | 28.7 | 37.6/54.0 | 95.2 | 18.8 | 0.763 ± 0.004 | 0.004 | tie group |
| R6 | H4 absolute rate + waveform | LGBM, all features + rhythm + p_af | 65.5 | 64.1 | 30.7 | 35.6/53.5 | 95.6 | 21.2 | 0.760 ± 0.006 | 0.004 | tie group |
| R7 | R6 regularised | LGBM-reg, all + rhythm + p_af | 68.0 | 66.3 | 30.6 | 29.2/47.2 | 93.6 | 25.0 | 0.739 ± 0.004 | 0.006 | rejected |
| R8 | linear model | LR + rhythm + p_af | 65.7 | 54.9 | 23.6 | 24.2/40.7 | 77.0 | 16.5 | 0.685 ± 0.004 | 0.093 | rejected (V, ECE) |
| R9 | H3 without new data | LGBM-reg + rhythm + p_af, DS1 only | 53.4 | 57.1 | 23.5 | 30.7/46.8 | 90.6 | 15.7 | 0.711 ± 0.023 | 0.007 | confirms H1 matters more |
| C1 | H5 CNN with more patients | CNN, round-1 side inputs, pool (30 % N) | 53.9 | 62.8 | 28.4 | 26.2/40.8 | 87.4 | 21.6 | 0.714 ± 0.006 | 0.024 | rejected alone |
| C2 | H5 + rhythm side inputs | CNN, RR + rhythm + p_af side inputs | 62.1 | 65.1 | **36.5** | 27.6/40.3 | **81.5** | 17.3 | 0.692 ± 0.012 | 0.044 | ineligible alone (V < 85) |
| B1r | baseline | LR, RR only | 53.6 | 46.0 | 27.8 | 12.8/26.8 | 44.2 | 19.4 | 0.568 | 0.099 | baseline |
| B2r | baseline | LR, RR + morphology | 54.9 | 58.3 | 32.8 | 20.8/47.1 | 55.3 | 24.9 | 0.640 | 0.076 | baseline |
| E | ensemble | R5+R6 | 68.1 | 64.0 | 29.4 | 37.8/54.9 | 95.9 | 19.6 | **0.767 ± 0.004** | 0.005 | tie group (top score) |
| E | ensemble | R5+C1 | 68.3 | 65.2 | 27.9 | 36.9/49.7 | 95.9 | 20.7 | 0.764 ± 0.003 | 0.018 | tie group |
| E | ensemble | R5+C2 | 69.2 | 67.5 | 32.9 | 37.0/49.7 | 93.8 | 18.7 | 0.764 | 0.035 | tie group |
| **E** | ensemble | **R6+C2** | 64.3 | **68.0** | **33.8** | 34.4/49.4 | 93.7 | 20.4 | 0.758 ± 0.008 | 0.034 | **selected** (best high-S recall in tie group) |
| E | ensemble | R1+C1 | 60.5 | 65.3 | 29.6 | 30.0/43.9 | 91.6 | 21.8 | 0.740 ± 0.007 | 0.015 | outside tie group |

## Post-hoc analyses (development OOF only)
- **Hard AF gate** (S → N where p_af > θ), tested on the R5/R6 OOF:
  - θ = 0.9: AF false-S falls 18.8 → 5.9 %, DS1 S precision rises 38 → 53 %, score rises to 0.781.
  - But svdb S recall falls 63.6 → 52.9 %: 14.5 % of true S beats have p_af > 0.9.
  - **Rejected as the default**, because the directive says not to suppress genuine S beats. It is
    offered as an opt-in toggle.
- **AF model v1** used absolute RR and gave p_af ≈ 1.0 inside svdb 865's regular SVT run.
  - v2 uses scale-free inputs only: afdb CV AUC 0.972 (v1 0.989), DS1 AUC 0.960 (v1 0.929).
  - S beats with p_af > 0.5: 9 % (v1 20 %).
- **Irregular-rhythm warning.** Calibrated on DS1 60-s windows: p_af > 0.7 in > 50 % of beats.
  - It fires on 86 % of AF windows and 5.6 % of non-AF windows, but on 29 % of windows with
    > 20 % ectopy.
  - N–N interval filtering (dropping intervals next to V beats) cut ectopy false alarms to 0 but also
    AF sensitivity to 45 %. Rejected.
- **High-S failure analysis** (R1/R6 OOF):

  | Patient | S beats | Pattern | Model output |
  |---|---|---|---|
  | svdb 865 | 1,818 | Runs of up to 665 beats at RR 0.42 s | Called N (S recall 2 %) |
  | svdb 861 | 569 | Wide/aberrant QRS | Called V |
  | svdb 822 | 658 | Barely premature (RR 0.73 vs 0.78 s) | Called N |

  RR context cannot separate these from normal rhythm. P-wave or onset analysis is needed (not built).

## Cost
- LightGBM configs: 30–370 s for 3 seeds × 5 folds.
- CNN configs: ~26–32 min each (CPU, 30 % N subsample).
- Final model training: about 4 min.
- Serving: 30-min record in 2.5 s.

## Negative results kept on purpose
R2, R3, R4, R7, R8, C1, AF model v1, the hard AF gate, and N–N filtering. None is repeated without a
new hypothesis.
