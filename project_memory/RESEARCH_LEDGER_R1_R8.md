# Consolidated research ledger, rounds 1–8 (written at closure, 2026-12-21)

One entry per round. Every number is copied from the file named next to it; nothing here was re-computed except where
marked. Per-experiment detail stays in the round ledgers (`EXPERIMENT_LEDGER.md` for rounds 1–5, `EXPERIMENT_LEDGER_R6.md`
to `_R8.md`), which are unchanged.

**Evidence labels.** DEV = development cross-validation (patient-grouped, used for choices). EXT = independent external
test, run once with a frozen model. DESC = run once, descriptive only (no target, or not usable for a decision).
INVALID = a run kept on record but not valid. NM = not measurable.
**Modes.** REF = classifier at reference beat positions. E2E = the app's own detector, as a user would run it.
Intervals are 95 % bootstrap; the resampling unit is named where it is not the patient.

---

## Round 1 (2026-12-16)
- **Question:** can a patient-independent beat classifier reach S recall ≥ 75.9 %, V recall ≥ 77.7 %, review capture ≥ 90 %?
  (`planning/SUCCESS_CRITERIA.md`)
- **Baseline:** linear models on RR (B1) and RR + morphology (B2).
- **Data:** MIT-BIH DS1 (22 patients) development; DS2 (22) holdout; svdb (78) external. Paced records excluded.
- **Split:** patient-grouped 5-fold CV inside DS1. The "trap": a random beat split gives S recall 0.95, the patient split 0.11 (`results/trap_demo.json`).
- **Candidates:** LR, LightGBM variants, CNN, CNN + LightGBM (E1–E6, `project_memory/EXPERIMENT_LEDGER.md`).
- **Selected:** `E_cnn+lgbm_inv_irreg_reg` (DEV macro-F1 0.696).
- **Results:** DS2 S recall 20.8 %, V 93.7 % (EXT, REF; `results/RESULTS.md`). svdb S 66.0 %, V 83.4 % (EXT, REF).
- **Negative findings:** record 232 (sustained S) almost entirely missed; AF causes false S; detector fix prompted by a DS2 observation (disclosed, KNOWN_FAILURES #3).
- **Decision:** round-1 model shipped; archived in `models/round1`.

## Round 2 (2026-12-16)
- **Question:** does more development data (svdb) and rhythm context fix S?
- **Baseline:** round-1 model.
- **Data:** development 100 patients (DS1 22 + svdb 78); afdb (25) for an RR-only AF model; INCART (32 patients) reserved; DS2 = previously inspected holdout.
- **Rule (frozen first):** mean stratum macro-F1; V ≥ 0.85, S precision ≥ 0.20, ECE ≤ 0.05; ties → high-S recall (`planning/DECISION_LOG.md`).
- **Candidates:** 14 configurations + 5 ensembles (`experiments/EXPERIMENT_REPORT_R2.md`). Selected R6 LightGBM + C2 CNN.
- **Results (EXT, REF):** INCART S 95.2 % / precision 27.7 %, V 89.3 %; DS2 S 23.4 %, V 95.7 % (`results/final_r2_*.json`). Calibration worse (DS2 ECE 0.020 → 0.076).
- **Negative findings:** adding svdb raised DEV S recall 51 → 73 %; rhythm features and soft p(AF) did not move AF false S; AF model v1 learnt "fast = AF" (replaced); hard AF gate loses 11 % of real S (opt-in only).
- **Decision:** round-2 model deployed; archived in `models/round2`.

## Round 3 (2026-12-16/17)
- **Question:** context features and better calibration for S and AF.
- **Baseline:** round-2 model. **Benchmarks reserved first:** European ST-T (edb, 79 subjects) and Long-Term AF (ltafdb, 84 records) (`e9e8f70`).
- **Rule:** `project_memory/ROUND3_PROTOCOL.md` (constraints C1–C5, gain ≥ 0.005).
- **Candidates:** D1–D5 (calibration), A1, A2a, A2b, C1, A3, A3e. **Accepted:** D5 (decoupled calibration), A2b (context, +0.0050 DEV).
- **Results (EXT, REF):** edb S 80.0 % (70.9–92.1, subjects), S precision 8.7 %, V 93.0 % (85.3–97.4), dECE 0.016; ltafdb S 88.9 %, V 72.2 %, AF false S 30.3 %, dECE 0.083 (records resampled: subject count not published) (`experiments/INDEPENDENT_TEST_REPORT_R3.md`).
- **Negative findings:** high-S DEV recall 0.30–0.35 for every family; P-wave features worsened AF false S; F recall ~19 %.
- **Decision:** round-3 model deployed (`478d5cc`); archived in `models/round3`.

## Round 4 (2026-12-17/18)
- **Question:** AF false S, noise false V, fiducial mismatch, calibration.
- **Baseline:** round-3 model (B4). **Benchmark reserved first:** VitalDB Arrhythmia, 482 cases / 473 subjects (L4).
- **Development additions:** Noise Holter DB (258 subjects), ltdb (7), subject-grouped.
- **Rule:** `project_memory/ROUND4_PROTOCOL.md`.
- **Candidates (all rejected):** AF1, AF2, P1, P2, V1, S1, CAL1, CAL2. AF2 cut NH AF false S 0.283 → 0.180 but broke svdb S recall (−0.029).
- **Results:** L4 run 1 INVALID (loader timebase; detector Se 0.41; kept in `results/final_r4_l4_INVALID_timebase.json`). Run 2 after a label-free fix (Se 0.993), EXT, REF: S outside AF 47.9 % (35.9–61.5), V 91.2 % (87.3–95.0), AF false S 36.6 %, capture 75.5 %, dECE 0.066 (0.151 in AF) (`experiments/INDEPENDENT_TEST_REPORT_R4.md`). 1 of 5 targets met.
- **Engineering:** clean-environment refit reproduced the round-3 LightGBM exactly (max |Δp| 0.0).
- **Decision:** round-3 model kept, byte-identical.

## Round 5 (2026-12-18)
- **Question:** atrial-organisation (ATR) and P-region deviation (PDEV) features for S and AF.
- **Baseline:** B4. **Reserved first (`f6fdc5a`):** MGH/MF (beat-level), SHDB-AF (rhythm-level).
- **Rule:** `project_memory/ROUND5_PROTOCOL.md`, applied by code (`results/selection_r5.json`).
- **Candidates:** AF3, AF3b (weight error disclosed, D-AF3b), P3, N3, S2; ablation PDEV-only. **Accepted: S2** (DEV macro-F1 +0.0056, threshold +0.005; DS1 S recall 64.7 → 68.1 %; high-S S recall 0.348 → 0.342, not improved).
- **Results:** MGH/MF failed the label-free validity check (detector Se 0.978) → NM, never run. SHDB-AF, EXT, REF: AF false S 24.7 % (target ≤ 20 % missed); pre-declared intervals not computed (disclosed, D-CI).
- **Engineering:** clean-environment refit identical; 30 min 1.46 s; 24 h 1.81 GB.
- **Decision:** **S2 deployed** (`5b28f2a`). It is still deployed at closure.

## Round 6 (2026-12-19)
- **Question:** S prematurity, template contamination, noise robustness, train/serve fiducial gap.
- **Baseline:** S2. **Reserved first:** Icentia11k (800 subjects, sha256-locked sample), CPSC 2021 (105 subjects).
- **Rule:** `research/EXPERIMENT_PLAN_R6.md` §5 (frozen `344631e`).
- **Candidates (all rejected):** A6 (local dispersion), B6 (slow-beat P template), C6 (noise augmentation), D6 (detector-position rows).
- **Results (EXT):** Icentia11k REF: S outside AF 85.0 % (75.3–92.6), V 80.7 % (73.8–86.6), S precision 32.6 %, V precision 40.2 %, capture 98.9 %, dECE 0.020, AF false S 25.6 % (22.4–28.6). E2E: V recall 79.3 %, precision 6.6 %, false V 480/h (pre-declared definition; post-hoc DESC split: 257 extra detections, 176 Q stretches, 48 real N/S) against 21 true V/h. CPSC 2021: AF false S 29.5 % (26.2–32.7). (`experiments/INDEPENDENT_TEST_REPORT_R6.md`)
- **Correction recorded:** the NH S-precision part of constraint C7 was vacuous (NH S labels excluded), so it could not reject anything; no decision changed.
- **Decision:** S2 kept.

## Round 7 (2026-12-20)
- **Question:** noisy events and AF transitions.
- **Baseline:** S2. **Reserved first:** CPSC 2020 (10 patients), nsrdb (18), IRIDIA-AF (60 of 152 patients).
- **Rule:** `research/EXPERIMENT_PLAN_R7.md` (event filter must cut false V/h ≥ 20 %).
- **Candidates (all rejected):** A7 event validator as flag (−16.1 %), D7 as gate (−12.6 %; first run INVALID, harness temperature bug, corrected run kept), B7_side, B7_past (no effect near boundaries).
- **Results (EXT, E2E, patients resampled):** CPSC 2020 V recall 91.5 % (58.3–97.2, 8 patients with V), V calls not on a V label 216/h (95–376); IRIDIA-AF AF false S 25.5 % (21.9–29.5), within 10 beats of a boundary 63.3 % (58.4–68.1); nsrdb 5.4 V/h in labelled time, 65.6/h over all recorded time (`results/r7/final_l7.json`). All three targets missed.
- **Negative finding:** after an electrode comes off, S2 calls about 40 % of residual events V.
- **Decision:** S2 kept.

## Round 8 (2026-12-20)
- **Question:** can invalid signal (electrode off, flatline, severe artefact) be found and kept from becoming N/S/V calls, without losing real V?
  Secondary (AF transitions) not started: 5 usable S beats near AF boundaries in 1,000 unused Icentia patients; 100 required.
- **Baseline:** S2. **Reserved first:** Long-Term ST (69 of 80 subjects after an overlap test with edb), CinC 2017 (8,528 recordings), BUT QDB (sealed).
- **Rule:** `project_memory/ROUND8_PROTOCOL.md` D1–D10, patient bootstrap; amendments dated in the file.
- **Candidates (all rejected):** G1 (amplitude + recurrence), G2 (fixed limits), G3 (small learned window model, 3 seeds).
  G3: found 99 % of natural dead time but V calls in injected electrode residue were still 66 % of S2's; hid 4.5 % of real V in NH N1 (limit 3 %).
- **DEV finding (E0):** with 70 % of a recording dead, V recall in the readable rest falls 0.954 → 0.68–0.78; removing dead events before features restores 0.950 (perfect mask, ceiling); hiding classes afterwards restores nothing.
- **Results (DESC, S2 only, E2E):** Long-Term ST V recall 88.0 % (82.7–94.0), S recall 90.4 % (80.6–96.3), V precision 30.3 % (12.9–58.7), V calls not on a V label 95.6/h (38.1–175.7; 82 % from 8 people); CinC 2017 normal recordings 345 V/h (328–363, recordings resampled). BUT QDB not run: independent electrode-off accuracy NM. (`experiments/INDEPENDENT_TEST_REPORT_R8.md`)
- **Engineering:** 24-h peak memory 1.84 → 1.59 GB with identical output; empty-input crash fixed; flat-signal warning wording corrected.
- **Decision:** S2 kept. The gate code stays in `rhythmcheck/validity.py` as an unused research option.

## Across rounds
- Eight rounds; candidates accepted only in rounds 1–3 and 5. **No candidate in rounds 6–8 replaced S2.**
- Rejected approaches (no not-yet-tested variant is implied): AF reweighting (AF2, AF3, AF3b), hard AF gate, P features alone (A1),
  RR episodes (S1), GRU (A3), hierarchical (C1), SQI routing (P1), noise extras as Q (N3), non-premature template (V1),
  canonical fiducial (P2), detector-position training (P3, D6), AF-conditional calibration (CAL1), label-shift EM (CAL2),
  local dispersion (A6), slow-beat template (B6), noise augmentation (C6), event validator (A7, D7), AF context (B7),
  validity gates (G1–G3).
