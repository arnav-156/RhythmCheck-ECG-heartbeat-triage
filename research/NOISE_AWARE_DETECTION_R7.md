# Round 7, Track A: noise-aware detection

Development data only (CORE, NH, LONG). Rule and candidates frozen in 6ce02b2, rule code in cdc2e68, results from
`results/r7/{validator,A7_flag,D7_gate,event_states,tradeoff_validator}.json`.

**Result: both candidates are rejected. S2's handling of noise stays as it is.**

## 1. The mechanism being tested
The audit showed that half to two thirds of S2's false V calls in noise sit on detections that match no heartbeat
(N1: 531 of 1,033 per hour; N2: 1,311 of 1,994). S2 has no step that asks "is this event a heartbeat at all?".

Hypothesis: a model trained to separate matched from unmatched detections, using the detector's own evidence at
that event (contrast, width, spacing, noise around it, template match), removes those calls without hiding real V.
This differs from what failed before: round 4 P1 and round 6 C6 used window-level quality or noisy training copies,
not an event-level question.

## 2. Candidates
| | Change | What happens to a low-validity event |
|---|---|---|
| **A7_flag** | after classification | a **V call** below θ_A becomes Q "possible noise artefact", stays in the review list, and the reason names the original V call |
| **D7_gate** | before feature extraction | any event below θ_D is dropped, so it also stops disturbing its neighbours' RR and context features |

- Validator: LightGBM, 18 inputs, patient-grouped out-of-fold on CORE at clean, 12, 6, 0 and −6 dB.
- Thresholds come from CORE only, from the share of real beats that may be lost: θ_A = 0.050 (1 % of real V),
  θ_D = 0.018 (0.25 % of N, S or V). Both are stable over seeds (θ_A 0.045–0.052).
- No filter is allowed to "win" by suppressing hard beats: V recall counts every reference V beat, and a V call
  turned into Q counts as a lost V.

## 3. Results
Seed means. B = S2. Intervals are 95 % patient bootstrap, except false V on NH (97.5 % upper bound used by A1).

| Metric | S2 | A7_flag | D7_gate |
|---|---|---|---|
| NH pooled false V/h | 699 | 587 (**−16.1 %**) | 611 (**−12.6 %**) |
| paired difference per hour | | −113 (−136 to −91) | −88 (−113 to −66) |
| NH clean / N1 / N2 false V/h | 115 / 1,033 / 1,994 | 88 / 789 / 1,778 | 93 / 781 / 1,893 |
| LONG false V/h | 52.0 | 46.9 | 50.2 |
| NH pooled V recall | 0.704 | 0.703 (diff −0.001; lower bound −0.003) | 0.704 (+0.000; −0.002) |
| V recall NH clean / N1 / N2 | 0.695 / 0.749 / 0.807 | 0.694 / 0.745 / 0.807 | 0.696 / 0.753 / 0.789 |
| NH pooled V precision | 0.115 | 0.134 | 0.130 |
| V review capture NH / LONG | 0.936 / 0.918 | 0.936 / 0.918 | 0.935 / 0.917 |
| Review share NH / LONG | 0.517 / 0.250 | 0.517 / 0.250 | 0.494 / 0.249 |
| Synthetic noise, matched V kept at clean / 12 / 6 / 0 dB | | 0.998 / 0.996 / 0.992 / 0.985 | 1.000 / 0.999 / 0.997 / 0.996 |

| Rule | A7_flag | D7_gate |
|---|---|---|
| A1 false V/h falls ≥ 20 % on NH | **fail** (16.1 %) | **fail** (12.6 %) |
| A2–A8, P1, P2, P3 | pass | pass |

The falls are real (the intervals exclude zero) but smaller than the 20 % that was fixed beforehand. The rule is not
relaxed.

## 4. Event audit
Every reference beat and every detection has one final state (`scripts/event_states_r7.py`; per-event table in
`data/cache/r7/states_*.npz`, counts in `event_states.json`). Seed-0 validator, NH:

| Event | Count | S2 says V | A7: V call flagged uncertain | D7: rejected by filter |
|---|---|---|---|---|
| Reference V, detected | 4,447 | 3,182 | 6 | 1 |
| Reference V, **missed by the detector** | 71 | never reaches the classifier | same | same |
| Reference N, detected | 126,509 | 10,083 | 178 | 66 |
| Extra detection | 24,690 | 14,335 | 3,725 | 4,751 |

LONG: 715 of 64,095 reference V beats are missed by the detector; A7 flags 32 real V calls and 744 of 1,737 V calls
on extra detections.

## 5. Why they fell short
1. **The validator does what it was built for, and no more.** A7 takes out 26 % of V calls on extra detections and
   under 2 % of V calls on real N beats. On NH, 41 % of V calls on labelled non-V events lie on real N beats that
   noise makes look wide. An event validator has no reason to reject them: they *are* heartbeats.
2. **The thresholds are strict because synthetic noise is harsher than ambulatory noise.** θ_A allows a loss of 1 %
   of V over all noise levels, most of which falls at −6 dB. On NH the real loss was 0.1–0.2 %.
3. **Removing events first (D7) brought no extra benefit.** The expected repair of neighbouring beats did not show:
   V recall moved by less than 0.001 on NH and LONG, and by −0.019 in N2 (161 V beats). A7 gets a larger fall
   without deleting anything, so it is the better starting point for later work.

**Correction during the round.** The first D7 run passed temperature-scaled probabilities to a calibrator fitted on
unscaled ones. Every confidence in re-extracted recordings was shifted, which looked like a loss of review capture
on LONG (−0.009, a failed A5). It was found because removing about 560 events seemed to unflag 14,500 beats.
Predicted classes were not affected, so A1 is the same in both runs. The invalid output is kept as
`results/r7/D7_gate_INVALID_temperature.json`; a regression test now compares the harness with the deployed
predictor.

## 6. Post-hoc view (not a candidate, not a decision)
`scripts/curve_r7.py` was run **after** the rejection. On NH a threshold of 0.10 gives 542 false V/h (−22.5 %) at
V recall 0.701 (−0.003); 0.20 gives 465 (−33.6 %) at 0.698 (−0.006). Such a threshold would probably have met A1.

This is not evidence that a passing model exists. The threshold was read off the same data the rule is judged on.
It is a hypothesis for a later round, which must fix the threshold from data other than NH and confirm it on
recordings not used here.

## 7. What remains true about S2
- In clean ambulatory ECG S2 makes 115 false V/h (NH) and 52/h (LONG). In noise it makes 1,000–2,000/h.
- The app already warns about noisy recordings. It does not mark single events as doubtful.
- The detector misses 3.1 % of V beats in clean CORE. No classifier change can recover these.
