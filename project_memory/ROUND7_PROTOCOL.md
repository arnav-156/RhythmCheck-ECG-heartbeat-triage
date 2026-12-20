# Round 7 protocol (FROZEN before any candidate is trained and before any L7 label is parsed)

Baseline **B = S2**, the deployed model. Plan, candidates and thresholds: `research/EXPERIMENT_PLAN_R7.md`.
Audit: `research/AUDIT_R7.md`. Evaluation primitives: `rhythmcheck/evalr7.py`, tested in `tests/test_round7.py`.

## 1. Validity of every metric
- A rate needs a population with valid labels and a non-zero denominator. Otherwise its value is the string
  `NOT_MEASURABLE`, never 0. `evalr7.require` raises if a rule tries to use such a value.
- Population audit:

| Metric | Population | Valid? |
|---|---|---|
| V recall, precision, false V/h | NH (N, V labels), LONG, CORE | yes. NH `A` positions are excluded (below) |
| S recall and precision | CORE (DS1, svdb), LONG recall | yes |
| S precision or recall on NH | — | `NOT_MEASURABLE`: no valid S labels. **Removed** (it was the vacuous part of round-6 C7) |
| AF false-S | NH AF strips (N label), CORE AF beats, AFDB beats inside AF | yes. On AFDB it is an S-call rate inside AF, false by convention |
| S calls near an AF boundary, AF side | AFDB | yes, same convention |
| S recall within 10 beats of an AF boundary | DS1 has 10 such S beats | `NOT_MEASURABLE` in development and in L7. No claim will be made |
| S recall during AF | DS1 has 16 such S beats | `NOT_MEASURABLE` |
| High-S recall | CORE high-S records | yes |

- **NH `A` labels** are not reliable atrial beats (amendment A-NH, round 4). V calls on them are counted as
  `excluded_label` and reported, never judged.

## 2. False-V attribution (pre-registered; the round-6 split was post hoc)
- **Matching:** greedy one-to-one, nearest first per reference beat, tolerance 150 ms, at 360 Hz
  (`metrics.match_peaks`). Reference positions are never moved to a detection.
- **Duplicates:** a second detection near an already matched beat stays unmatched, so it counts as an extra.
- Every final V call falls in exactly one bucket (asserted): true V; false on N; on S; on F; on Q; on an extra
  detection; excluded label.
- Reported separately: each bucket per hour, **missed true V** (reference V without a final V call, including
  beats the detector missed), V recall and precision per noise stratum, and the combined reviewer-facing
  **false V per hour** = all false buckets.
- Where normal beats are not labelled (CPSC 2020) only "on an S label" and "on no label" can be separated.

## 3. Decision policy per metric
| Policy | Metrics | Why |
|---|---|---|
| **Confidence bound on the paired difference** | primary false-V reduction; primary AF-transition reduction | an improvement claim must exclude zero at patient level |
| **Non-inferiority, lower bound of the paired difference** | V recall on NH pooled; S recall outside AF on CORE | critical sensitivities with enough patients (130+ and 60+) for an informative bound |
| **Non-inferiority, point estimate** | V recall on LONG (7 patients) and per NH stratum; S, F, high-S; calibration; workload; missed detections | too few patients or events for a useful bound, or three-seed means as in earlier rounds. Bounds are still reported |
| **Absolute limit** | latency, memory, within-208 F | engineering limits |
| **Descriptive** | V and S precision components, S calls outside AF near a boundary, episode-length strata, every L7 subgroup | no valid or stable threshold exists |

For L7 targets (section 6) a sensitivity target counts as **met only if the 95 % lower bound meets it**. "Point
estimate only" is reported as "not established".

## 4. Statistics
- **Unit:** patient (subject or record; one record per patient in every set used, except NH strips, which are
  grouped by subject). Beats are never treated as independent.
- **Bootstrap:** patient resampling with replacement, 2,000 resamples, seed 0, percentile intervals of pooled
  ratios (`evalr7.cluster_bootstrap`). Comparisons with S2 are paired: the same resampled patients for both.
- **Levels:** 95 % two-sided. The two primary reductions use **97.5 %**, because each track has two candidates
  (Bonferroni). The final pick needs both primaries, so no further correction is applied to the conjunction.
- **Patients without positives** stay in the resampling and contribute nothing to that ratio. The number of
  patients that do contribute is reported.
- **Missing or invalid records** are listed with the reason and counted. None is dropped silently.
- **Seeds:** 0, 1, 2 with the patient-grouped folds of rounds 2–6. Point values are seed means.
- Per-record and per-patient outputs are stored.

## 5. Order of work (each step committed before the next)
1. Audit, protocol and plan (this commit).
2. L7 reservation: files, checksums, patients, headers. No label read.
3. Detector-validity gate on reference positions.
4. Candidates; frozen rule; pick.
5. One L7 run; report. L7 is then consumed.

## 6. Locked benchmark L7
| Part | Data | Claim it can support |
|---|---|---|
| **L7-V** | CPSC 2020 training set, 10 patients, about 244 h | V recall and combined false V/h on a wearable |
| **L7-N** | nsrdb, 18 subjects without significant arrhythmia | false V/h with full attribution |
| **L7-AF** | IRIDIA-AF, 60 random patients, first day | S calls inside AF, by distance to onset and offset |

**Frozen vocabulary.** CPSC 2020: `V_ref` → V, `S_ref` → S, nothing else is labelled. nsrdb: AAMI mapping of
earlier rounds; non-beat codes ignored. IRIDIA-AF: rhythm inside an annotated episode = AF, otherwise not AF.
**Channel:** the first channel (nsrdb, IRIDIA-AF), the only channel (CPSC 2020).
**Inclusion:** every reserved record that can be read. NaN handling as deployed.

**Validity gate** (positions only, no model):
- *L7-N*: round-6 criteria. G1 pooled Se ≥ 0.99; G2 at least 90 % of records with Se ≥ 0.95; G4 at least 95 % of
  records with |median offset| ≤ 50 ms. PPV, duplicates and a T-wave check (extras 0.2–0.45 s after a reference
  beat) are reported.
- *L7-V*: only V and S positions exist. G1v pooled Se over V and S labels ≥ 0.95; G4v at least 90 % of patients
  with ≥ 20 labels have |median offset| ≤ 50 ms. The limit is lower than for L7-N because ectopic beats are the
  harder part: in development the detector finds 0.969 of V beats in clean CORE. Detector PPV is
  `NOT_MEASURABLE`.
- *L7-AF*: no beat positions exist, so detector sensitivity is `NOT_MEASURABLE`. Integrity checks only: episode
  times inside the recording, at least 50 patients with a readable signal, and median detected rate 30–220 bpm in
  at least 95 % of patients. The end of an episode is the first normal beat (dataset definition), so boundaries
  carry an uncertainty of about one beat.
- **If a part fails:** no model is run on it, no threshold is relaxed, no label is moved, no record is removed. The
  failure is reported.

**What is run.** S2, the pick (if different), and any candidate that passed its own track but was not picked
(descriptive). L7 results never change the pick.

**Targets on L7** (bound-based, section 3): V recall ≥ 0.80 (L7-V); false V/h on L7-N descriptive against 10/h;
AF false-S ≤ 0.20 and ≤ 0.25 within 10 beats of a boundary (L7-AF; upper bound). These are goals, not
predictions: S2 missed comparable ones in round 6.

## 7. Amendments
Any later change is added here with its date, reason and what had already been seen.

- **2026-12-20, A-N1 (after the L7 gate, before any model was run on L7).** Seen: gate output and label positions, no
  model output. nsrdb has stretches without any label (detector PPV 0.960; up to 13,489 unmatched detections in a
  record, of which at most 1,031 lie in a T-wave window). A detection there may be a real unlabelled beat. Therefore
  stretches with more than 3 s between consecutive labels, before the first label or after the last one are
  **unannotated**: their detections and hours are left out of the false-V rate and reported separately. The all-hours
  rate is reported as well.
- **2026-12-20, A-N2 (same moment).** Noise strata for L7-V and L7-N, missing from the first version: 2.5-s blocks by
  `dsp.noise_index`; clean ≤ 0.025 (the deployed `NOISE_LIMIT`), moderate 0.025–0.05, heavy > 0.05. A reference
  beat takes the stratum of its own block, so beats the detector missed are included. Blocks with too little signal
  between QRS complexes to measure are counted as `unmeasured`.
- **2026-12-20, analysis fix (after the L7 run, before any L7 metric was seen).** The report script stopped on an
  assertion: a detection and the reference beat it matches can lie in neighbouring noise blocks, so one beat was counted
  in two strata. As A-N2 says, the reference beat's block decides; the matched detection now takes it. Saved model
  outputs were not recomputed. Pooled figures cannot change.
