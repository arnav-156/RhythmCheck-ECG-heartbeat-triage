# Round-3 Protocol (pre-registered 2026-12-16, before any round-3 experiment or benchmark look)

## Data roles
| Data | Use in round 3 |
|---|---|
| DS1 (22) + svdb (78) = 100 patients | Development. GroupKFold(5, shuffle=True, random_state = 0, 1, 2) by patient, **the same folds as round 2**, so round-2 OOF arrays are valid baselines |
| afdb | AF rhythm model only (RR + rhythm labels), as in round 2 |
| DS2, INCART | Locked, consumed. Never loaded by round-3 development code |
| edb (L1), ltafdb (L2) | Locked round-3 benchmarks (`BENCHMARK_REGISTRY.md`). Loaded only by `scripts/benchmark_r3.py` (aggregate manifest) and `scripts/final_eval_r3.py` (one final run) |

All preprocessing statistics are label-free and computed per record. Anything fitted is fitted inside
training folds only: calibration parameters, ensemble weights, feature scalers and sequence-model
normalisation. A cross-fitted calibrator for fold k is fitted on the OOF predictions of the other
four folds.

## Baseline (B)
Round-2 deployed model E = R6 (LightGBM, `all_rhythm_af`) + C2 (CNN, `rr_rhythm_af` side inputs),
probability mean, global temperature. Dev OOF (mean of 3 seeds), from `results/cv_r2.json`:

| Metric | Value |
|---|---|
| score | 0.758 |
| S recall DS1 / svdb / high-S | 0.643 / 0.680 / 0.338 |
| S precision DS1 / svdb | 0.344 / 0.494 |
| V recall DS1 / svdb | 0.937 / 0.885 |
| F recall (pooled dev) | 0.016 |
| AF false-S | 0.204 |
| ECE (cross-fitted T) | 0.034 (R6 alone: 0.004) |
| capture / review @ τ = 0.7 | 0.903 / 0.223 |

## Hypotheses and experiments (one change per experiment)
| ID | Track | Hypothesis (falsifiable) | Change vs its parent | Accept if (dev, mean of 3 seeds) |
|---|---|---|---|---|
| D1 | Calibration | The ensemble's ECE comes from averaging a sharp LightGBM with a mis-calibrated CNN; calibrating each member before averaging restores ECE ≤ 0.01 | per-member cross-fitted T, then average | ECE ≤ 0.015, leave-source-out ECE not worse |
| D2 | Calibration | Class-dependent miscalibration remains after one T | vector scaling (per-class scale + bias on log-probs), cross-fitted | ECE and class-wise ECE lower than D1 by ≥ 0.003 **and** selection constraints hold (it can move argmax) |
| D3 | Calibration | Per-source T (DS1 vs svdb) helps | diagnostic only | **Not deployable**: the source of an upload is unknown. Reported, never selected |
| D4 | Ensemble | The CNN adds S recall but costs calibration; a lower CNN weight is a better trade | weight w_LGBM ∈ {0.5, 0.6, 0.7, 0.8, 1.0}, chosen inside folds (nested on OOF of the other folds by score) | selection rule below |
| F1 | F class | Dev F recall is unestimable by patient-grouped CV (373/438 F beats are in record 208) | analysis: (a) pooled grouped-CV F recall; (b) **within-208 temporal check**: train on all other patients + first half of 208, test on second half of 208 | report only; becomes constraint C3 |
| A1 | Sustained / non-premature S | S beats that are not premature still carry an abnormal P wave (morphology, polarity, PR) relative to the record's dominant rhythm | add label-free P-region features from the existing −250…0 ms window: correlation and distance to the record's median P template, P polarity, P peak latency vs record median, P-region kurtosis/skewness, P energy ratio | highS S recall +0.05 **or** score +0.005, constraints hold |
| A2 | Rhythm onset | A sustained ectopic run is visible as a change of state, not as prematurity | add context features: RR and template-correlation of beats i±1, i±2, and the change of median RR / P-correlation between the previous and next 25 beats | as A1 |
| A3 | Sequence model | A bidirectional GRU over per-beat feature sequences (51-beat context) learns rhythm states that fixed context features miss | GRU on standardised per-beat features (RR, rhythm, record-relative, P features if A1 accepted), trained per fold, served in NumPy | as A1; serving ≤ 10 s for 30 min |
| B1 | AF vs ectopy | P-wave absence statistics (Ladavich & Ghoraani 2015) separate AF from frequent ectopy better than RR alone | the A1 features (P-region statistics) evaluated on the AF stratum | AF false-S −0.03 without svdb S recall loss > 0.02 |
| C1 | Aberrant S vs V | A two-stage model (abnormal vs N, then S/V/F) separates aberrant S from V better than direct 5-class | hierarchical LightGBM on the same features as the best direct model | S→V confusions −10 % relative, V recall not lower by > 0.01, score not lower |

The order follows value per CPU hour: D1–D4 and F1 (post-hoc on existing OOF), then A1/B1, A2, C1, A3.
Each accepted change becomes the parent of the next. A rejected change is recorded and not retried
without a new hypothesis.

## Frozen selection rule (round 3)
All values are dev OOF, mean over seeds 0–2, after the candidate's own cross-fitted calibration.

**Constraints (all must hold):**
- **C1** V recall ≥ baseline − 0.02 in both strata (DS1 ≥ 0.917, svdb ≥ 0.865).
- **C2** S precision ≥ 0.20 in both strata.
- **C3** F, two checks:
  - pooled dev F recall ≥ baseline − 0.02;
  - within-208 temporal F recall ≥ baseline's − 0.05 (F1 (b)).
- **C4** Calibration: top-label ECE ≤ 0.03 overall and ≤ 0.05 in each source.
- **C5** AF false-S rate ≤ baseline + 0.02 (≤ 0.224).
- **C6** Serving: NumPy only (no torch); 30-min record ≤ 10 s on the dev machine.

**Score:** mean over the DS1 and svdb strata of macro-F1(N,S,V), as in round 2.

**A candidate beats its parent if it meets all constraints and either:**
- score ≥ parent + 0.005, better in every seed; or
- high-S S recall ≥ parent + 0.05 with score ≥ parent − 0.005.

**Final pick:** the best accepted candidate. Ties within 0.005 go to higher high-S S recall, then lower
AF false-S, then lower serving cost.

If no model change is accepted, the round-2 classifier stays. A calibration-only change may still be
adopted if it meets C1–C6 and lowers ECE.

Pareto table (score, high-S S recall, AF false-S, ECE, F) is reported for all candidates.

## Final benchmark run
Once the final model is committed:
- run `python -m scripts.final_eval_r3 edb` once;
- run `python -m scripts.final_eval_r3 ltafdb` once.

Report everything, including failures. Development numbers, internal validation, and locked-benchmark
numbers are always labelled as such.

## Reproducibility
- Seeds: 0, 1, 2 (folds and models).
- Results: `results/cv_r3.json`; OOF arrays in `results/oof_r3/` (git-ignored).
- Commands: `experiments/EXPERIMENT_REPORT_R3.md`.
- Training needs torch (CPU). The clean training environment is described in `requirements-train.txt`.

## Amendments (dev-only, logged before running)
- **2026-12-16, D5** (after D1–D4): vector scaling calibrates well (ECE 0.004) but its argmax undoes class
  balancing (S recall 0.64 → 0.38). Hypothesis: **decouple decision and displayed probability**.
  - The class decision stays the balanced model's argmax.
  - The displayed per-class probabilities come from cross-fitted vector scaling.
  - Calibration for the decision is measured as ECE of (p_cal[pred], pred == y).
  - The review rule is pred ≠ N or p_cal[pred] < τ, with τ re-chosen on dev OOF as the smallest
    value with capture ≥ 0.90.

  Accept if decision-ECE ≤ 0.03 overall and ≤ 0.05 per source (C4), the class metrics are unchanged by
  construction, and dev review workload at capture 0.90 is not higher than B's by more than 0.03.
