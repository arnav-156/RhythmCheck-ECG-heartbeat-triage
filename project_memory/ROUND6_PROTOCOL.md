# Round 6 protocol (frozen before any L6 label is read and before any round-6 model experiment)

## Data roles
| Role | Data | Use |
|---|---|---|
| Development | CORE = DS1 + svdb (GroupKFold 5 by record/patient, seeds 0–2, folds as round 5); NH (Clean + N1/N2; `A` excluded per A-NH); LONG (ltdb); AFDB (AF model only, reported only) | All training, selection, ablations |
| Noise source | nstdb `bw`, `em`, `ma` noise records (no labels used) | Augmentation candidates only |
| **Locked L6-B** | Icentia11k 1.0: `random.Random(20261219)` sample of 800 patients, 1 seeded random segment each (`benchmarks/r6_selection.json`) | Final run only |
| **Locked L6-AF** | CPSC 2021 1.0.0: every record with `.dat/.hea/.atr` | Final run only |

## L6 definitions
- **Lead:** app rule (MLII, else II, else channel 0). Icentia has one channel. CPSC: lead II when named,
  otherwise channel 0; the header names are recorded at reservation.
- **Unit:** one record = one upload. The subject is the bootstrap unit (Icentia: patient id; CPSC:
  `data_<n>`).
- **Labels (pre-registered WFDB→AAMI, as all rounds):**
  - N, L, R, e, j → N; A, a, J, S → S; V, E → V; F → F; /, f, Q → Q.
  - Non-beat codes are excluded and counted.
- **Rhythm:** the last "(XXX" aux mark before each beat. AF = AFIB or AFL.
- **Evaluation population:** beats labelled N, S or V (F reported if present; Q excluded). Precision is
  "among N/S/V/F-labelled beats".
- **AAMI in AF:** AF-conducted beats are N. **AF false-S** = share of N-labelled beats inside AF intervals
  that are called S.
- **Eligibility** (as round 5):
  - S ≥ 500 beats from ≥ 15 subjects;
  - V ≥ 1000 beats from ≥ 20 subjects;
  - AF in ≥ 20 subjects with ≥ 100 AF beats each.
  - An ineligible component is "not measurable" and is never replaced.

## Detector-validity gate (label-free with respect to classes; frozen)
Run per component before the manifest step and before any model run. Reference beats = beat annotations
outside the AAMI Q class, i.e. the evaluation population. The symbols are used only for that mask.
Matching tolerance 150 ms, app preprocessing + detector at 360 Hz.

| Criterion | Threshold |
|---|---|
| G1 pooled detector Se | ≥ 0.99 |
| G2 share of records with Se ≥ 0.95 | ≥ 0.90 |
| G3 share of subjects with Se ≥ 0.95 | ≥ 0.90 |
| G4 share of records with \|median signed detector − reference offset\| ≤ 50 ms | ≥ 0.95 |

- **Descriptive only:** pooled +P, Se on all beats including Q, the offset distribution, and records with
  Se < 0.9.
- **On failure:**
  - diagnose with timing and metadata only and log an amendment;
  - a re-check is allowed only for a loader or timebase *bug* in our code;
  - no threshold change, no realignment to our detector, no record exclusion;
  - a component that still fails is **unusable** and not run.

## Metrics (final run; all saved per record in `results/r6/final_l6_records/`)
- **L6-B, reference beats** (classifier at refined reference positions, as all rounds):
  - per class: recall, precision, F1;
  - macro-F1 (N, S, V);
  - confusion matrix;
  - prevalence;
  - S recall outside AF and inside AF;
  - per-subject recall distribution and subjects with V recall < 0.5;
  - review capture (S, V, F) and review fraction at the deployed τ;
  - decision-ECE, top-label ECE, Brier score and log loss on the displayed probabilities.
- **L6-B, end to end** (app detector):
  - detector Se / +P;
  - missed-beat and extra-detection rates;
  - e2e S/V recall and precision (unmatched detections called S/V count as false positives);
  - false V per hour.
- **AF** (both components):
  - AF false-S and its record median;
  - V-call rate in AF;
  - non-AF S-call rate;
  - AF false-S by AF-burden tertile of the record;
  - transition beats (≤ 10 beats from an AF onset or offset) versus interior AF beats;
  - p_af AUC.
- **Confidence intervals:** subject bootstrap, 2000 resamples, percentile 95 %.
  - Paired model differences (candidate − S2, S2 − round 3) are bootstrapped on the same resamples.
- **Models:** the selected model (S2 if no candidate passes), S2, round 3, round 2, B2r, B0.

## Pre-declared L6 targets (project targets; reported, not used for selection)
| Target | Threshold |
|---|---|
| L6-B S recall (outside AF) | ≥ 75.9 % |
| L6-B V recall | ≥ 77.7 % |
| L6-B review capture (S, V, F) | ≥ 90 % |
| L6-B decision-ECE | ≤ 0.05 |
| AF false-S, L6-AF | ≤ 0.20 |
| AF false-S, L6-B AF intervals | ≤ 0.20 (if eligible) |

## Final run
- **Preconditions:**
  - development experiments done;
  - the pick committed;
  - artefacts and `scripts/final_eval_r6.py` committed, with per-record outputs and the bootstrap built in
    and smoke-tested on development records;
  - the gate passed.
- **Runs:** each valid component once. Everything is reported as produced. L6 is then consumed.
- **If the script fails mid-run** before writing outputs: a crash with no metric seen may be fixed and
  rerun, and this is disclosed. A completed run is never repeated.

## Amendments
None. Two notes were recorded at the manifest step, 2026-12-18. Each is based on annotation structure only;
no model output on L6 had been seen, and **no rule changed**.
- **N1 (Icentia rhythm end marks).**
  - Icentia closes rhythm intervals with a `)` aux mark. The frozen rule ("last `(XXX` mark before each
    beat") ignores close marks.
  - Beats after a close mark are almost all Q: 779 269 non-AF-rule and 62 358 AF-rule Q beats, which are
    excluded from the evaluation population.
  - Under the frozen rule, 1 744 of the 211 379 N-labelled AF beats (0.8 %) lie after a close mark, plus
    55 V beats. They stay AF as frozen; the expected effect on AF false-S is negligible.
- **N2 (CPSC 2021 beat labels).**
  - The CPSC 2021 annotations carry beat classes (A 41 271, a 3 916, V 47 231, E 807, F 195; `+` and `?`
    are non-beat or unknown and excluded).
  - The final-evaluation script computes the beat-level metrics on CPSC too. They are reported as
    **supplementary, descriptive results**.
  - The pre-declared beat-level targets remain those of L6-B (Icentia). CPSC's only target is AF false-S.

## Final run record (2026-12-19)
- Pick committed first: no candidate accepted, S2 stays (59a46fb). Script: 48abcdc (adds crash resume and
  atomic per-record writes; smoke re-run on development records unchanged).
- Icentia (800 records) and CPSC (1425 records) each run once, without crash or rerun; all per-record outputs
  saved before metrics. Results: `results/r6/final_l6.json`. **L6 is consumed.**
- Post-hoc, descriptive only: false-V/h split by source (`results/r6/final_l6_falseV_breakdown_posthoc.json`).
