# Round-3 Experiment Report (development data only)

**Protocol.** Set in `project_memory/ROUND3_PROTOCOL.md`, frozen and committed (`e9e8f70`) before any experiment.
- Data: 100 development patients (MIT-BIH DS1 22 + svdb 78).
- Folds: GroupKFold(5, shuffle, seeds 0–2) by patient, identical to round 2.
- Each value is the mean of 3 seeds of pooled out-of-fold predictions.
- No locked benchmark (DS2, INCART, edb, ltafdb) is loaded by any script in this report.

**Raw results:** `results/cv_r3.json`. OOF arrays: `results/oof_r3/` (git-ignored, reproducible).

**Metric definitions:**
- **score**: mean macro-F1(N,S,V) of the DS1 and svdb strata.
- **dECE**: ECE of the shown probability of the decided class.
- **review@90**: share of beats flagged at the smallest τ with ≥ 90 % capture of S+V+F.

## Track D — calibration (post-hoc on the round-2 OOF of R6 and C2)
Command: `python -m scripts.calib_r3` then `python -m scripts.calib_r3 --d5`

| Exp | What | score | S rec DS1/svdb | V rec DS1 | ECE (top-label) | ECE DS1/svdb | class-wise ECE | Brier | log loss | leave-source-out ECE | Decision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B | mean(R6, C2) → global T (round-2 recipe) | 0.758 | 64.3/68.0 | 93.7 | 0.034 | 0.030/0.040 | 0.043 | 0.139 | 0.323 | 0.037 | baseline |
| D1 | per-member T → mean | 0.753 | 63.8/68.3 | 92.7 | 0.066 | 0.064/0.069 | 0.054 | 0.148 | 0.324 | 0.072 | **rejected**: averaging calibrated members is under-confident |
| D1b | D1 → global T | 0.753 | 63.8/68.3 | 92.7 | 0.026 | 0.025/0.031 | 0.041 | 0.140 | 0.316 | — | rejected: score −0.005 (member re-weighting moves the argmax) |
| D2 | mean → vector scaling | 0.755 | **38.1/47.8** | **86.7** | **0.004** | 0.017/0.007 | **0.003** | **0.088** | **0.194** | **0.014** | **rejected as decision rule**: argmax reverts to true priors and loses S/V recall (fails C1) |
| D3 | per-source T (needs the source label) | 0.758 | = B | = B | 0.035 | 0.031/0.039 | 0.042 | 0.139 | 0.329 | — | diagnostic only (not deployable); no gain anyway |
| D4 | per-member T, weighted mean, w chosen in folds | 0.761 | 65.3/65.7 | 95.4 | 0.034 | 0.033/0.035 | 0.035 | 0.119 | 0.264 | — | rejected: +0.0025 < 0.005; ECE fails C4. Chosen w_LGBM mostly 0.8 |
| **D5** | **decision = argmax of the balanced ensemble; shown probabilities = cross-fitted vector scaling** | 0.758 (= B) | = B | = B | **dECE 0.0056** | 0.019/0.011 | — | — | — | — | **accepted** (amendment logged before running) |

D5 vs B on the same decisions:
- dECE 0.034 → **0.006**;
- τ for 90 % capture 0.68 → 0.93;
- review workload at 90 % capture 21.7 % → **20.8 %**.

**Why:** the class-balanced model's probabilities encode balanced priors. Vector scaling (per-class
scale and bias on log-probabilities) restores true priors and fixes class-dependent miscalibration
that one temperature cannot. Using it only for display keeps the balanced decision.

**Deployed as:** `Predictor.meta["vector"]` plus `Predictor.predict()`, which returns (decision,
shown probabilities). Tested in `tests/test_round3.py`.

## Track F — fusion beats
- 373 of the 438 development F beats are in record 208 (DS1). Under patient-grouped CV the F recall of
  every pooled model is 0.01–0.02 (B 0.016), because when 208 is held out almost no F examples remain.
  Development data cannot estimate patient-independent F recall.
- F1(b), the within-208 temporal check (train on everyone else + the first half of 208, test on its
  second half), measures F learnability.
- Baseline (R6 + C2), within-208: F recall **0.902**, F ppv 0.819, V recall 0.990, identical in all 3 seeds
  (train half 250 F, test half 123 F). F is learnable inside a patient. The pooled failure is
  cross-patient generalisation from one F-rich patient, which no feature change can fix with these data.
- C3(b) for candidates: within-208 F recall ≥ 0.902 − 0.05 = **0.85**.

## Track A / B / C — model changes
Command: `python -m scripts.experiments_r3 run CONFIG`, `ens A B`, `cmp A B`.

**Evaluation level.** Each component change is first scored alone against its parent component (diagnostic).
The constraints and the "beats parent" test are applied to the deployable form: the change's LightGBM
component averaged with the unchanged CNN C2, compared with baseline B = mean(R6, C2). C5 (AF false-S
≤ 0.224) is defined on B (0.204 + 0.02).

### Component level (LightGBM, parent R6 = `E3_R6_lgbm_allrhythmaf_pool`)

| Exp | Change | score | Δ per seed | high-S S rec | AF false-S | S→V | V rec DS1/svdb | F rec | dECE | review@90 | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R6 | parent | 0.760 | — | 0.307 | 0.212 | 1370 | 0.956/0.885 | 0.010 | 0.004 | 0.209 | parent |
| A1 | + 9 P-wave features | 0.765 | +0.004/+0.004/+0.007 | 0.309 | **0.252** | 1156 | 0.946/0.870 | 0.008 | 0.006 | 0.245 | **rejected**: fails C5; high-S +0.002 (A1 hypothesis not supported). B1 (P features separate AF) also rejected: AF f-waves look like odd P waves |
| A2a | + P + 14 context features | 0.771 | +0.008/+0.007/+0.017 | 0.315 | **0.226** | 1220 | 0.941/0.868 | 0.008 | 0.006 | 0.222 | component fails C5 by 0.002; vs A1 the context cuts AF false-S by 0.026 (isolated odd P ≠ AF) |
| A2b | + 9 RR/template context features (no P-derived: drops pc_m1, pc_p1, pc_prev25, pc_next25, run_oddp) | 0.766 | +0.005/+0.000/+0.012 | 0.326 | 0.202 | 1320 | 0.947/0.886 | 0.011 | 0.005 | 0.200 | passes as component |

### Deployable level (component + C2, parent B)

| Candidate | score | Δ per seed vs B | mean Δ | high-S S rec | AF false-S | S→V | V rec DS1/svdb | S ppv DS1/svdb | dECE (DS1/svdb) | review@90 | Constraints | Beats B? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B = R6 + C2 | 0.758 | — | — | 0.338 | 0.204 | 1279 | 0.937/0.885 | 0.344/0.494 | 0.006 (0.019/0.011) | 0.208 | — | — |
| A2a + C2 | 0.767 | +0.006/+0.008/+0.014 | +0.0091 | 0.339 | 0.220 | 1172 | 0.924/0.878 | 0.354/0.515 | 0.006 (0.018/0.010) | 0.206 | C1, C2, C4, C5 pass; C3(b) not run | yes |
| A2b + C2 | 0.763 | +0.003/+0.003/+0.008 | **+0.0050** | **0.348** | 0.198 | 1257 | 0.929/0.887 | 0.359/0.514 | 0.007 (0.019/0.011) | 0.206 | C1, C2, C4, C5 pass; C3(b) pending | yes, by **0.00003** |

**Pick under the frozen rule:**
- A2a and A2b differ by 0.004 in score, within the 0.005 tie band.
- The tie goes to the higher high-S S recall: A2b 0.348 vs A2a 0.339. **A2b + C2** is the provisional pick.
- A2a's AF false-S (0.220) is 0.004 under the C5 limit, and its component alone fails C5.

**Caveat:** A2b clears the "beats parent" margin by 3 × 10⁻⁵. That passes the letter of the rule but
is inside seed noise. The gains are real but small: high-S S recall +0.009, AF false-S −0.006. This is
not the sustained-S fix that A1–A2 hoped for (high-S S recall stays ≈ 0.35).

**C3(b) within-208 F for A2b + C2:** F recall 0.908 (seeds 0.927/0.911/0.886), F ppv 0.839, V recall
0.992. Baseline 0.902; the floor is 0.85 → **pass**.

### On the new parent A2b

| Exp | Change | score | Δ per seed vs A2b | high-S S rec | AF false-S | S→V | V rec DS1/svdb | F rec | dECE | review@90 | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | hierarchical: N-vs-abnormal, then S/V/F/Q (same features) | 0.763 | +0.001/+0.004/−0.014 | 0.299 | 0.186 | 1315 | 0.940/0.881 | 0.007 | 0.005 | 0.211 | **rejected**: −0.003 score, high-S −0.027. S→V barely changes (−5): Track C hypothesis (a separate S-vs-V stage fixes aberrant S) not supported |
| A3 | bidirectional GRU over 128-beat chunks of 24 per-beat scalars (no waveform, no P) | 0.724 | — | 0.304 | 0.203 | 1744 | **0.842**/0.854 | 0.053 | 0.005 | 0.223 | alone fails C1 (DS1 V < 0.917). Tested as a third ensemble member below |

| A3e | A2b + C2 + A3 (3-member mean) | 0.764 | +0.008/−0.002/−0.004 | 0.322 | 0.205 | 1476 | 0.919/0.893 | 0.025 | 0.006 | 0.198 | **rejected**: +0.0005, not better in every seed; high-S −0.026; S→V +219 |

Neither a stage-wise classifier nor a beat-sequence model learned the sustained-S rhythm state that
round 2 lacked: high-S S recall stays 0.30–0.35 across every architecture tried.

## Selection (frozen rule) and Pareto view

Every preregistered hypothesis (D1–D5, F1, A1–A3, B1, C1) has been run. The last three changes (C1, A3, A3e)
did not beat the parent, so the loop stops at a plateau.

| Candidate (deployable form) | score | high-S S rec | AF false-S | V rec DS1/svdb | within-208 F | dECE | review@90 | Pareto status |
|---|---|---|---|---|---|---|---|---|
| B = R6 + C2 (round 2) | 0.758 | 0.338 | 0.204 | 0.937/0.885 | 0.902 | 0.006 | 0.208 | dominated by A2b |
| **A2b + C2 (selected)** | 0.763 | **0.348** | **0.198** | 0.929/0.887 | 0.908 | 0.007 | 0.206 | front |
| A2a + C2 | **0.767** | 0.339 | 0.220 | 0.924/0.878 | not run | 0.006 | 0.206 | front (best score, worst AF false-S) |
| A2b + C2 + A3 | 0.764 | 0.322 | 0.205 | 0.919/0.893 | not run | 0.006 | **0.198** | front (lowest review, highest svdb V) |

**Selected: A2b + C2.**
- It beats B by the rule: +0.0050, positive in every seed.
- It wins the score tie with A2a on high-S S recall.
- Every constraint holds:
  - C1: V recall 0.929 / 0.887 against floors of 0.917 / 0.865.
  - C2: S ppv 0.359 / 0.514.
  - C3: pooled F 0.014 against B's 0.016 and a floor of −0.004; within-208 F 0.908 against a floor of 0.85.
  - C4: decision ECE 0.007, with 0.019 / 0.011 per source.
  - C5: AF false-S 0.198 against a limit of 0.224.
  - C6: checked after training.

**Honest size of the change:** the gain over round 2 is small, and its margin over the rule is within seed noise.
- The S-related improvements are high-S S recall +0.009, AF false-S −0.006 and S ppv up.
- V recall on DS1 falls by 0.008.
- The calibration gain (D5) is the larger round-3 change.
