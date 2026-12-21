# Round-4 Protocol (pre-registered 2026-12-17, before any round-4 experiment or benchmark look)

Dataset choice and reasons: `research/DATASET_RESERVATION_R4.md`. Registry: `BENCHMARK_REGISTRY.md`.

## Data roles
| Data | Round-4 role |
|---|---|
| CORE = DS1 (22) + svdb (78) = 100 patients | Development. GroupKFold(5, shuffle, random_state 0/1/2) by patient — **the same folds as rounds 2–3**, so round-3 OOF arrays are valid baselines |
| NH = Noise Holter DB (258 subjects, strips) | Development, new. Validation stratum for every candidate (models trained on CORE folds; NH prediction = mean of the 5 fold models of a seed). Used for **training** only in experiments that say so, then with subject-grouped 5-fold CV over NH |
| LONG = ltdb (7 records, 14–22 h) | Development, new. Long-recording validation stratum (V recall, drift). Never trained on |
| afdb | AF rhythm model (RR only), unchanged unless an experiment says otherwise |
| nstdb (bw, ma, em) | Synthetic noise injection on CORE records (robustness analysis) |
| DS2, INCART, edb, ltafdb | **Consumed. Never loaded by round-4 development code** |
| L4 = VitalDB Arrhythmia (+ VitalDB lead-II waveforms) | **Locked primary benchmark.** Loaded only by `scripts/benchmark_r4.py` (aggregate manifest) and the single final evaluation. No VitalDB waveform (annotated or not) is used in development |

## L4 benchmark definition (fixed now)
- **Cases:** every case in the annotation package whose VitalDB record has a `SNUADC/ECG_II` track and
  at least one non-Noise annotated beat. Cases are mapped to VitalDB `subjectid`; the bootstrap unit is
  the subject.
- **Signal:** `SNUADC/ECG_II` at 500 Hz, read from the PhysioNet VitalDB `.vital` file (SHA-256 checked
  against PhysioNet `SHA256SUMS.txt`). Analysis window = [first annotated beat − 60 s, last annotated
  beat + 60 s], clipped to the record. The window is passed to the app pipeline exactly as an upload
  would be (it resamples internally).
- **Missing data:** NaN samples are linearly interpolated if the gap is ≤ 0.5 s, else set to 0 (flat).
  A reference beat whose ±1 s neighbourhood is > 10 % NaN is excluded and counted.
- **Annotation mapping:** Normal → N, Supraventricular → S, Ventricular → V, Unclassifiable → Q.
  The exact code strings are read from the files and recorded in the manifest; any other code is
  excluded and counted. No F class exists.
- **AF stratum:** beats whose rhythm label is atrial fibrillation (case-insensitive match of
  "atrial fibrillation"). Bad-signal-quality-flagged beats: reported as a separate stratum, included in
  the primary analysis.
- **Annotated spans (for end-to-end):** maximal runs of consecutive annotated beats whose gaps are
  ≤ 3 s. Detector Se/+P and end-to-end class metrics count only detections inside spans (± 0.15 s).
  Spans shorter than 30 s are excluded from end-to-end and counted.
- **Eligibility** (checked on the aggregate manifest only): S-eligible if ≥ 1,000 S beats from ≥ 20
  subjects; V-eligible if ≥ 1,000 V beats from ≥ 20 subjects; AF-eligible if ≥ 20 subjects have
  ≥ 100 AF beats. A failed criterion means the claim is not made; no substitute set is chosen afterwards.

## Baseline B4 = round-3 deployed model (A2b LightGBM + C2 CNN, vector display, τ 0.94)
CORE OOF, mean of 3 seeds (`results/cv_r3.json`, `E3_A2_lgbm_all_ctxrr+C2_cnn_rhythmaf_pool`):

| Metric | Value |
|---|---|
| score (mean macro-F1 DS1, svdb) | 0.763 |
| S recall / ppv DS1 | 0.647 / 0.359 |
| S recall / ppv svdb | 0.684 / 0.514 |
| V recall / ppv DS1 | 0.929 / 0.672 |
| V recall / ppv svdb | 0.887 / 0.776 |
| high-S S recall | 0.348 |
| AF false-S (CORE, 3,789 AF beats) | 0.198 |
| F recall pooled / within-208 | 0.014 / 0.908 |
| decision-ECE all / DS1 / svdb | 0.007 / 0.019 / 0.011 |
| review at capture 0.90 | 0.206 |

NH, LONG and end-to-end values of B4 are measured in experiment E0 before any candidate is trained.

## Experiments (one change each; order = value per CPU hour)
| ID | Track | Hypothesis (falsifiable) | Change | Evidence |
|---|---|---|---|---|
| E0 | Pipeline | Detector-induced errors (extra/missed/misplaced beats) explain a large share of end-to-end S/V precision loss | **Analysis only**: error attribution on CORE, NH, LONG in reference-beat and end-to-end modes; noise strata (NH quality labels; nstdb injection on CORE) | Pan & Tompkins 1985; Clifford et al. 2012 |
| E1 | AF | p_af is reliable enough to condition on; AF false-S concentrates where p_af is high | **Analysis only**: p_af ROC on NH/CORE AF labels; false-S by p_af bin | — |
| E2 | V | V misses are concentrated in a few records and are explained by morphology drift, sampling rate or detector error, not by global class weighting | **Analysis only**: per-record V recall vs fs, QRS width, template correlation over time (LONG), detector error | de Chazal & Reilly 2006 |
| P1 | Pipeline | A label-free signal-quality index (agreement of two QRS detectors, bSQI) identifies regions where detections are unreliable; routing them to review raises end-to-end precision of non-reviewed decisions | bSQI per beat; low-SQI beats get the review flag (class unchanged). Exact detector change may be amended after E0 (logged before running) | Li, Mark & Clifford 2008; Clifford et al. 2012 |
| AF1 | AF | AF beats have fibrillatory TQ activity (4–10 Hz) and no consistent P wave; true S ectopy has an organised atrial wave | atrial-activity features: TQ-segment 4–10 Hz power after average-beat subtraction, P-template consistency over the local 8 beats | Stridh & Sörnmo 2001; Ladavich & Ghoraani 2015; Petrėnas et al. 2015 |
| AF2 | AF | AF false-S is a training-distribution gap (too little beat-labelled AF in CORE) | add NH to training (subject-grouped CV over NH) | — |
| V1 | V | Record-global templates drift on long recordings; a local (rolling, ±5 min) template restores V separation | template features computed against a rolling local template | Llamedo & Martínez 2012 |
| S1 | Sustained S | Sustained S runs are rhythm *episodes* with abrupt onset/offset; episode-level features (from change-point segmentation of RR) identify them where fixed ±25-beat windows (round-3 A2) did not | change-point episode features: episode rate vs record baseline, distance to onset, episode length | — |
| CAL1 | Calibration | The ltafdb decided-class ECE regression is AF prior shift; calibrating separately for p_af ≥ 0.5 and < 0.5 (deployable: p_af is computed from the signal) fixes it | AF-conditional vector scaling, cross-fitted | Guo et al. 2017 |
| CAL2 | Calibration | Per-record unsupervised prior adaptation (EM on the record's own predictions) improves display calibration under prior shift without labels | Saerens et al. 2002 EM on displayed probabilities (decision unchanged) | Saerens et al. 2002; Alexandari et al. 2020 |

Accepted changes become the parent of the next. A rejected change is recorded and is not retried without
a new hypothesis. **Amendments** (dev-only) must be written in this file before the amended experiment runs.

## Frozen selection rule (round 4)
All values are development values, mean over seeds 0–2, after the candidate's own cross-fitted calibration.
Strata: DS1, svdb (CORE OOF), NH, LONG. "B" = the current parent (initially B4).

**Constraints (all must hold):**
- **C1 V:** V recall ≥ B − 0.01 on DS1, svdb and LONG; V ppv ≥ B − 0.03 on DS1 and svdb.
- **C2 S:** S recall ≥ B − 0.02 and S ppv ≥ B − 0.02 on DS1 and svdb.
- **C3 F:** pooled F recall ≥ B − 0.02; within-208 temporal F recall ≥ 0.85.
- **C4 Calibration:** decision-ECE ≤ 0.03 overall and ≤ 0.05 in each of DS1, svdb, NH; class-wise ECE
  (mean over N/S/V) ≤ B + 0.01.
- **C5 AF:** NH AF false-S ≤ B + 0.01 and CORE AF false-S ≤ B + 0.02.
- **C6 Serving:** NumPy only (no torch); 30-min record ≤ 10 s; 24-h synthetic record peak RAM ≤ 2 GB.
- **C7 End-to-end** (app detector, CORE + NH): S ppv and V recall ≥ B − 0.02; detector Se ≥ B − 0.001.
- **C8 Stability:** number of dev patients (≥ 10 V beats) with V recall < 0.5 ≤ B's count + 1.

**Score:** mean macro-F1(N,S,V) over DS1, svdb and NH.

**A candidate beats its parent** if it meets all constraints and any of:
1. score ≥ B + 0.005 and better in every seed;
2. NH AF false-S ≤ B − 0.03 with score ≥ B − 0.005;
3. mean V recall (DS1, svdb, LONG) ≥ B + 0.02 with score ≥ B − 0.005;
4. high-S S recall ≥ B + 0.05 with score ≥ B − 0.005;
5. pipeline change only (P1): end-to-end S and V ppv of non-reviewed beats ≥ B + 0.02 with review
   workload ≤ B + 0.03 and capture ≥ 0.90;
6. calibration change only: decision-ECE or class-wise ECE lower by ≥ 0.003 overall **and** on the NH
   AF stratum, decision unchanged.

**Final pick:** the best accepted candidate. Ties within 0.005 of score go, in order, to: higher end-to-end
precision, lower NH AF false-S, higher mean V recall, higher high-S S recall, lower serving cost.
If nothing is accepted, the round-3 model stays and round 4 reports a negative result.
A Pareto table (score, NH AF false-S, mean V recall, high-S S recall, decision-ECE, e2e S ppv, review
load, latency) is reported for every candidate.

**Stopping (plateau):** stop when every planned experiment has run and no track has a new, untested
hypothesis, or after two consecutive rejections within a track. At most one follow-up per track.

## Final benchmark run (once)
After the final model is committed: build the L4 cache, then run the final evaluation **once** for the
round-4 pick, the round-3 model, the round-2 model and baseline B2r on the same reference beats.
Report: per-class Se/+P/F1; macro-F1; per-subject S/V recall with subject-bootstrap 95 % CIs; AF
stratum (AF false-S); bad-quality stratum; decision, top-label and class-wise ECE; Brier; log loss;
review capture/workload at the frozen τ; detector Se/+P and end-to-end class metrics inside annotated
spans; paired subject bootstrap round 4 − round 3. Everything is reported as produced. No retuning
afterwards: a round 5 needs another benchmark.

**Pre-declared targets on L4:** S recall ≥ 75.9 %, V recall ≥ 77.7 %, review capture ≥ 90 % (carried
over), AF false-S ≤ 0.20, decision-ECE ≤ 0.05.

## Reproducibility
Seeds 0–2. Results `results/cv_r4.json`; OOF arrays `results/oof_r4/` (git-ignored). Commands in
`experiments/EXPERIMENT_REPORT_R4.md`. Clean environments: serving venv (requirements.txt) and training
venv (requirements-train.txt).

## References
Pan J, Tompkins WJ. IEEE TBME 1985. · Li Q, Mark RG, Clifford GD. Physiol Meas 2008. · Clifford GD et al.
Physiol Meas 2012. · Stridh M, Sörnmo L. IEEE TBME 2001. · Ladavich S, Ghoraani B. Biomed Signal Process
Control 2015. · Petrėnas A et al. Comput Biol Med 2015. · de Chazal P, Reilly RB. IEEE TBME 2006. ·
Llamedo M, Martínez JP. IEEE TBME 2012. · Guo C et al. ICML 2017. · Saerens M et al. Neural Comput 2002. ·
Alexandari A et al. ICML 2020.

## Amendments (dev-only, logged before running)
- **2026-12-17, A-NH (before any model was run on NH).** Structure check of the NH development data
  (labels only, no model): all 6,130 strips are 200 Hz; median strip 10 s (5th–95th pct 5–57 s);
  310 subject prefixes; symbols are N, A, V and comments, **no `S`**. `A` is implausible as an atrial
  premature beat in noisy strips: N2 strips have 36,026 `A` vs 14,195 `N`, N1 11,423 vs 29,573, Clean
  96 vs 85,927. So `A` in NH does not mean S reliably. Changes:
  - NH is **not** used for S metrics and is **removed from the score**: score = mean macro-F1(N,S,V)
    over DS1 and svdb, as in round 3.
  - NH metrics (Clean + N1 strips with ≥ 5 annotated beats): V recall/ppv on N- and V-labelled beats
    (A-labelled beats excluded); **NH AF false-S** = share of N-labelled beats in strips whose events
    include "A. Fib." that are called S; decision-ECE on N/V beats.
  - Detector Se/+P on NH counts every annotated beat (N, A, V) as a true QRS, reported by quality
    class (Clean, N1, N2).
  - C4 per-stratum decision-ECE applies to DS1, svdb and NH (N/V beats only).
- **2026-12-17, A-E2E (before any candidate was trained).** End-to-end classification on CORE would need
  out-of-fold models applied to detected beats, but CNN fold models were never saved (only OOF on
  reference beats), and the deployed model is in-sample on CORE. So:
  - **C7 is measured on NH (Clean + N1) and LONG**, which are external to CORE: candidate = its LightGBM
    fitted on all 100 CORE patients (seeds 0–2) + the C2 CNN, exactly as it would be deployed.
  - On CORE only the detector itself (Se/+P, label-free of the classifier) is reported.
  - NH / LONG validation metrics of every candidate are computed the same way (full-CORE fit).
- **2026-12-17, A-P2/V1 (after E0–E2 analyses, before any candidate ran).** E0/E2 findings (dev only) change
  two planned hypotheses:
  - **P2 (new, pipeline):** the classifier is trained on reference beats refined ±50 ms around the
    annotation, but served on detector fiducials. On CORE, 43 % of V beats (7 % of N) get a detector
    fiducial > 20 ms from the training fiducial; on LONG record 15814 e2e V recall falls 0.68 → 0.34 and
    beats off by > 20 ms have e2e V recall 0.19. Hypothesis: a canonical fiducial (`dsp.align_beats`:
    QRS-envelope maximum within ±100 ms, then ±50 ms refine), applied to annotations in training and to
    detections in serving, removes the mismatch (CORE V mismatch 43 % → 0.1 %, label-free check) and
    restores e2e V recall. Change: re-extract CORE with aligned reference beats, retrain the LightGBM
    (B4 config) and the C2 CNN (same architecture, seeds, folds); serve detector → align_beats.
    Accept by rule 3 (mean V recall) or rule 1, with e2e V recall on NH/LONG reported as primary evidence.
  - **V1 (replaces rolling-template V1):** LONG shows no drift-related V loss in reference mode (6 of 7
    records ≥ 0.82; 15814's loss is e2e, explained by P2). NH V misses instead have template correlation
    0.93–0.99 with their own segment median: in V-dense segments the median template is V-like.
    Hypothesis: a template built only from non-premature beats (pre_local ≥ 0.95) stays N-like and
    restores record-relative V separation. Change: 5 template features recomputed against that template
    (new block REC2).

## Amendment A-L4MAP (2026-12-17, before any model was run on L4)
This came out of building the cache, and only from the label vocabulary and the beat-type × rhythm
cross-table. No model output was used.

Problems found:
- The AF rule above (`"atrial fibrillation"` in the rhythm label) matched nothing. The dataset's AF label is
  the string `AFIB/AFL`: AF and flutter, not separated. There are 162,777 beat rows with that label, in 111
  cases.
- **Labelling convention differs from AAMI/MIT-BIH.** Inside `AFIB/AFL` episodes, 157,262 of 160,777
  typed beats are labelled `S`. VitalDB calls AF-conducted beats supraventricular. AAMI EC57 and the
  training data (MIT-BIH, svdb) label them N. Taking the labels as published would make L4 "S recall"
  mostly an AF-detection score. That is the "rhythm-level label silently treated as beat-level" case
  the directive forbids.

Harmonised mapping (primary, applied in `scripts/benchmark_r4.py`):
- AF = rhythm label `AFIB/AFL`. AF and flutter are pooled. MIT-BIH flutter beats are N as well.
- A beat typed `S` inside an `AFIB/AFL` episode becomes **N**. V and Unclassifiable beats inside AF keep
  their type.
- All other mappings are unchanged. S inside `SVTA`, `Patterned Atrial Ectopy`, `WAP/MAT`, `SND` and `AVB`
  stays S. That matches MIT-BIH, where SVTA and ectopic beats are S, and is an accepted residual
  ambiguity for `SND`/`WAP/MAT`.

Consequences:
- L4 S metrics are computed on beats outside AF. "L4 AF false-S" is the fraction of harmonised N beats
  inside `AFIB/AFL` that the model calls S, the same definition as on ltafdb and NH.
- Secondary, reported but not used for any target: S recall/ppv with the labels as published.
- Eligibility is re-run under this mapping. The pre-declared L4 targets are unchanged.

## Amendment A-L4TIME (2026-12-18, after the first L4 run, which is declared INVALID)
**What happened.** The single planned L4 run (round-4 model = round-3 B4, unchanged) was executed at
commit 8fb4345. Its detector agreement with the reference beats was Se 0.41 / +P 0.35; every other
database gives ≥ 0.99. Its numbers are kept as an invalid run in `results/final_r4_l4_INVALID_timebase.json`
and are reported, not hidden:
- S recall outside AF 0.22;
- V recall 0.52;
- AF false-S 0.12;
- capture 0.89;
- decision-ECE 0.125.

**Diagnosis (label-free: beat times only, no class labels or model outputs).**
- Each case has a constant offset of 0.2–3.4 s between the annotation times and the signal timeline,
  with no drift within a case.
- At the best lag the detector matches about 100 % of reference beats.
- The offset equals the ECG track's first record time minus the `.vital` file start in every case
  checked: 2.633 vs 2.60 s, 1.011 vs 0.965, 3.39 vs 3.375, 1.253 vs 1.24, 0.201 vs 0.245.
- So `time_second` is measured from the start of the ECG track. The loader measured it from the file
  start (`VitalFile.to_numpy` origin). The reference features were cut at the wrong positions, which makes
  the first run a data-loading failure, not a model measurement.

**Fix:** t_signal = time_second + (first ECG_II record time − file start). Nothing else changes.

**Validity check, declared before the rebuild:** pooled detector Se ≥ 0.99 against the corrected reference
positions (label-free). If it fails, L4 is reported as unusable and is not re-run again.

**Integrity note:**
- The model is fixed (no selection depends on L4).
- The fix and the validity check depend only on timing metadata.
- The corrected run is the second and final L4 run.
- Both runs are reported.

### A-L4TIME correction (2026-12-18, before any second model run)
- The validity check failed after the first fix: Se 0.407, identical to before. The applied offset was
  0 in every case, because a track-filtered `VitalFile` already sets `dtstart` to the first ECG_II
  record.
- The diagnosis is unchanged: the annotations count from the start of the **whole file**, and the loaded
  signal starts at the ECG track.
- The correct shift is t_signal = time_second − (first ECG_II record − file start), with the file start
  read from the header (`header_only=True`). It has the opposite sign of the first fix and the same
  magnitude.
- The validity check and the rule are unchanged. No model was run on the failed rebuild; only the
  label-free detector check was.

## Erratum (2026-12-21, closure audit)
The "Reproducibility" section above cites `experiments/EXPERIMENT_REPORT_R4.md`. That file was never written. The round-4
commands are in the round-4 table of `project_memory/EXPERIMENT_LEDGER.md` (column "Command") and the results in
`research/RESEARCH_REPORT_R4.md` and `experiments/INDEPENDENT_TEST_REPORT_R4.md`.
