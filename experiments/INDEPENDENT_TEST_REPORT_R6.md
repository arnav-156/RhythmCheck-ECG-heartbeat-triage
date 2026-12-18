# Round 6 independent test report (locked benchmark L6)

**Deployed model under test: S2** (round-5 model, unchanged). No round-6 candidate passed the frozen
selection rule (`results/r6/selection_r6.json`, commit 59a46fb), so this is S2's first test on L6, not a
test of a round-6 improvement.

- **Protocol:** `project_memory/ROUND6_PROTOCOL.md`. Benchmark reservation in b73b899, label-free validity
  gate passed in df98ffe, manifest in 2b3298e.
- **Run:** once per component on 2026-12-19, after the pick was committed (`scripts/final_eval_r6.py`,
  commit 48abcdc).
- **Outputs:** per-record outputs were saved before any metric was computed
  (`results/r6/final_l6_records/`, git-ignored because they derive from restricted data). All 800 + 1425
  records were written and no partial files remain.
- **Results:** `results/r6/final_l6.json`.
- **Intervals:** all intervals are subject-bootstrap 95 % CIs (2000 resamples).
- **Amendments:** none. Nothing was re-run, re-thresholded or excluded.

## L6-B: Icentia11k (800 segments, 800 subjects, 932 h, beat targets)

Evaluated beats: N 3 019 196, S 27 795, V 25 062. The 1 030 532 Q beats are excluded, as frozen.

| Pre-declared target | Threshold | S2 point | 95 % CI | Met (point estimate) |
|---|---|---|---|---|
| S recall outside AF | ≥ 0.759 | 0.850 | 0.753–0.926 | yes (the CI lower bound is just below) |
| V recall | ≥ 0.777 | 0.807 | 0.738–0.866 | yes (the CI lower bound is below) |
| Review capture S/V/F at τ 0.95 | ≥ 0.90 | 0.989 (review fraction 0.113) | n/a | yes |
| Decision-ECE | ≤ 0.05 | 0.020 | n/a | yes |
| AF false-S (L6-B AF intervals) | ≤ 0.20 | 0.256 | 0.224–0.286 | **no** |

The protocol states the targets as point thresholds. The CIs are shown so that "met" is not read as "met
with confidence": for S and V the lower bound falls under the target.

### Precision and the other models

| Model | S recall / precision outside AF | V recall / precision | macro-F1 (N, S, V) | decision-ECE |
|---|---|---|---|---|
| **S2 (deployed)** | 0.850 / 0.326 | 0.807 / 0.402 | 0.606 | 0.020 |
| round 3 | 0.849 / 0.324 | 0.788 / 0.404 | 0.600 | 0.021 |
| round 2 | 0.849 / 0.316 | 0.769 / 0.398 | 0.595 | 0.023 |
| B2r (RR + morphology LR) | 0.765 / 0.194 | 0.525 / 0.198 | 0.489 | 0.076 |
| B0 (all normal) | 0 / n/a | 0 / n/a | 0.330 | n/a |

- **Paired difference S2 − round 3** (same resamples):
  - V recall +0.018 (CI 0.004 to 0.037);
  - S precision +0.011 (0.007 to 0.016);
  - macro-F1 +0.006 (0.002 to 0.011);
  - S recall +0.001 (−0.009 to 0.012);
  - V precision −0.002 (−0.012 to 0.009).
- **S precision over all beats is 0.186:** most false S calls fall in AF.
- **Per-record recall:**
  - S: of 149 records with ≥ 20 S beats, 13 have recall < 0.5;
  - V: of 150 records, 27 have recall < 0.5.

### AF (Icentia)

- **AF false-S:** S2 0.256 (CI 0.224 to 0.286), against round 3 0.291 and round 2 0.293. B2r reaches 0.201,
  but at V recall 0.525.
- **Record median:** 0.267.
- **Transition vs interior beats:** 0.448 near AF onset or offset, 0.256 inside AF.
- **Other AF figures:**
  - V-call rate in AF: 0.103;
  - p_af beat AUC: 0.961;
  - e2e AF false-S: 0.243.

### End to end (app detector)

| Measure | Value |
|---|---|
| Detector sensitivity | 0.995 |
| Detector precision (+P) | 0.891 |
| Extra detections | 10.9 % (535 per hour) |
| e2e S recall / precision | 0.831 / 0.099 |
| e2e V recall / precision | 0.793 / 0.066 |
| False V per hour (pre-declared definition) | 480 |
| True V per hour | 21 |

A post-hoc breakdown splits the pre-declared false-V/h figure. It is descriptive only, computed afterwards
from the saved records, and stored in `results/r6/final_l6_falseV_breakdown_posthoc.json`:

| Source of false V calls | Per hour |
|---|---|
| Extra detections called V | 257 |
| Beats Icentia labels Q (unclassifiable) | 176 |
| Real N/S beats | 48 |
| Real N/S beats, at reference positions | 32 |

130 of the 800 records have more than 20 % extra detections. **On real Holter recordings, about 90 % ((257 + 176) / 480) of
false V alarms come from noise and unclassifiable stretches.** This is the round-6 noise failure (Track E;
NH all-strata e2e V precision 0.063), confirmed outside development data. C6 (noise augmentation) targeted
it, but failed its V-recall and S-precision constraints.

## L6-AF: CPSC 2021 (1425 records, 105 subjects, 480 h; target AF false-S only)

| Pre-declared target | Threshold | S2 | 95 % CI | Met |
|---|---|---|---|---|
| AF false-S | ≤ 0.20 | 0.295 | 0.262–0.327 | **no** |

- **AF false-S vs older models:** round 3 0.339, round 2 0.340, B2r 0.274.
- **AF false-S by position and record:**
  - record median: 0.305;
  - near AF onset or offset: 0.689; inside AF: 0.290;
  - lowest-burden tertile: 0.372.
- **Other AF figures:**
  - p_af AUC: 0.979;
  - e2e AF false-S: 0.280.

### Supplementary beat-level figures (descriptive, note N2: CPSC beat labels are not the target set)

- **Beat level:**
  - S recall outside AF 0.756, precision 0.502;
  - V recall 0.927 (CI 0.832 to 0.960), precision 0.562;
  - decision-ECE 0.048, top-label ECE 0.029;
  - capture 0.978 at a review fraction of 0.286.
- **S2 − round 3 V precision:** −0.013 (CI −0.020 to −0.006), so S2 is slightly worse on this measure here.
- **End to end:**
  - detector sensitivity 0.993, precision 0.971;
  - e2e V recall 0.853, precision 0.354;
  - false V 156 per hour.

## Interpretation (limits stated)

1. **Icentia:** S2 meets 4 of the 5 Icentia beat-level targets at the point estimate, in a population
   (Icentia11k, ambulatory patch) that no development set contains. The S and V CIs still reach below target.
2. **AF false-S:** the AF target (≤ 0.20) fails on both components. S2 cuts AF false-S by 0.035 (Icentia)
   and 0.044 (CPSC) against round 3, but about a quarter to a third of AF-conducted beats are still called S.
   This failure has been open since round 3 and is not solved.
3. **End to end on long Holter:** the app is not usable without human review. False V alarms (480/h on
   Icentia under the frozen definition) outnumber true V beats (21/h) more than 20 to 1, driven by detections in noise.
4. **No round-6 improvement is claimed.** No round-6 change reached the deployed model, so these results
   describe S2.
5. **Not a clinical claim:** this is a screening-project evaluation. It is not clinical validation, and
   RhythmCheck is not a diagnostic device.
