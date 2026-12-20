# RhythmCheck — ECG heartbeat triage (research demo)

> ⚠️ **Research demo, not a diagnostic tool.** Not clinically validated, not a medical device, no
> regulatory clearance. Do not use for diagnosis or treatment decisions.

**Live demo:** _not deployed yet — see [Deploy](#deploy-free)._ Free hosts sleep when idle; the first visit after a pause can take ~30–60 s to wake.

Upload a single-lead ECG (CSV or WFDB) or pick a demo record. RhythmCheck detects every
heartbeat, classifies it into the five AAMI classes (**N** normal, **S** supraventricular ectopic,
**V** ventricular ectopic, **F** fusion, **Q** other), highlights abnormal beats on the waveform,
shows a calibrated confidence for each beat, raises a **needs human review** flag, and warns about
noise, flat lead, impulse spikes and irregular (AF-like) rhythm.

## Status in one paragraph
**Round 8 (2026-12-20): no new model. Dead signal can be found, but no gate was safe enough to ship.**
- **Question:** can RhythmCheck recognise signal without a readable ECG (electrode off, dropout, severe artefact) and stop naming
  beats there, without hiding real ventricular beats?
- **Candidates.** Three gates under a rule frozen first ([protocol](project_memory/ROUND8_PROTOCOL.md)). **None passed**, so **S2 stays
  deployed**, unchanged. The best one found 99 % of natural dead stretches, but let most V calls on realistic electrode noise
  through and hid 4.5 % of real V beats in moderately noisy signal (limit 3 %).
- **AF transitions:** not started. 1,000 new patients contain 5 usable S beats near an AF boundary; 100 were required.
- **S2 on new people**, run once, end to end (95 % CIs):
  - Long-Term ST DB (69 people): V recall **88.0 %** (82.7–94.0), S recall 90.4 % (80.6–96.3), **96** false V calls per hour (38–176),
    82 % of them from 8 people;
  - CinC 2017 (hand-held, 5,076 normal recordings): **345** V calls per hour.
- **Still true:** the app cannot tell when an electrode has come off. It says so under the trace.
- **Reports:** [research report](research/RESEARCH_REPORT_R8.md), [independent test](experiments/INDEPENDENT_TEST_REPORT_R8.md),
  [critical review](research/ROUND8_CRITICAL_REVIEW.md), [ledger](project_memory/EXPERIMENT_LEDGER_R8.md).

**Round 7 (2026-12-20): no new model; S2 misses all three targets on a third external benchmark.**
- **Question:** can noisy detections and AF transitions be handled without losing real abnormal beats?
- **Candidates.** Four, under a rule frozen first ([plan](research/EXPERIMENT_PLAN_R7.md)). **None passed**, so **S2
  stays deployed**, unchanged.
  - Two "is this a heartbeat?" filters cut false V by 16 % and 13 % on noisy development recordings at almost no
    recall cost. The rule asked for 20 %.
  - Two AF-context features changed nothing near AF boundaries.
- **External test of S2**, run once, end to end (95 % patient-bootstrap CIs):
  - CPSC 2020 (10 patients): V recall **91.5 %**, but with a CI of **58.3–97.2** (target: lower bound ≥ 80 %); **216**
    false V calls per hour;
  - IRIDIA-AF (60 patients): **25.5 %** of beats in AF falsely called S (21.9–29.5; target ≤ 20 %), **63 %** within 10
    beats of an AF boundary;
  - nsrdb (18 healthy people): 5.4 false V per hour where labels exist, **65.6 over all recorded time**. The
    difference is mostly signal recorded after the electrodes came off, which S2 reads as beats.
- **Reports:** [independent test](experiments/INDEPENDENT_TEST_REPORT_R7.md),
  [critical review](research/ROUND7_CRITICAL_REVIEW.md), [ledger](project_memory/EXPERIMENT_LEDGER_R7.md).

**Round 6 (2026-12-19): no new model; first beat-level test of S2 on a new population.**
- **Setup.** A benchmark was reserved and checksum-locked before any round-6 experiment
  ([protocol](project_memory/ROUND6_PROTOCOL.md)):
  - Icentia11k (800 subjects, ambulatory patch, beat labels);
  - CPSC 2021 (105 subjects, AF episodes).
  - Both passed a label-free detector-validity gate.
- **Candidates.** Four single-variable candidates ran on 3 seeds (local-dispersion prematurity, a
  slow-beat P-wave template, noise augmentation, training at detector positions). The frozen rule
  accepted **none**, so **S2 stays deployed**, unchanged. Ledger:
  [EXPERIMENT_LEDGER_R6.md](project_memory/EXPERIMENT_LEDGER_R6.md).
- **Icentia11k**, run once (95 % subject-bootstrap CIs; the S and V lower bounds fall below target):
  - S recall outside AF **85.0 %** (75.3–92.6), target ≥ 75.9 %;
  - V recall **80.7 %** (73.8–86.6), target ≥ 77.7 %;
  - review capture 98.9 %, decision-ECE 0.020;
  - precision is low: S 32.6 % outside AF, V 40.2 %.
- **AF target missed on both components:** AF beats falsely called S are **25.6 %** (Icentia) and
  **29.5 %** (CPSC), target ≤ 20 %. Round 3 scored 29.1 % and 33.9 %.
- **End to end on long Holter (Icentia):** **480 false V calls per hour** against 21 true V. About 90 %
  of those false alarms come from noise and unclassifiable stretches.
- **Report:** [experiments/INDEPENDENT_TEST_REPORT_R6.md](experiments/INDEPENDENT_TEST_REPORT_R6.md).
- **Missing-data policy (new).** Gaps (NaN/inf) are kept, interpolated for analysis, and every beat
  touching a gap is flagged for review with a reason. Uploads with more than 5 % missing samples are
  rejected.

**Round 5 (2026-12-18): new deployed model, small development-only gain.**
- **Setup.** Two benchmarks were reserved before any round-5 experiment, and the selection rule was
  frozen first ([protocol](project_memory/ROUND5_PROTOCOL.md)):
  - MGH/MF (beat-level);
  - SHDB-AF (rhythm-level).
- **Candidates.** Five pre-registered candidates were tested; one passed. That one, **S2**, is now the
  deployed model.
  - **What it adds:** two P-wave/atrial blocks on top of the round-3 model.
  - **Size of the gain** (development cross-validation only): +0.006 macro-F1; MIT-BIH DS1 S recall
    64.7 → 68.1 %.
  - **Archive:** the round-3 model is archived byte-identical in `models/round3/`.
- **MGH/MF failed** a pre-declared, label-free data-validity check (beat-detector sensitivity
  97.8 % < 99 %).
  - Per the frozen rule it was reported unusable and **not run**.
  - So there is **no new external S/V result** this round.
- **SHDB-AF** (98 Holter records, 93 subjects), run once:
  - **24.7 %** of beats in AF are falsely called S (round 3: 26.5 %);
  - target ≤ 20 % **missed**.
- **Reports:**
  - [research/RESEARCH_REPORT_R5.md](research/RESEARCH_REPORT_R5.md);
  - [experiments/INDEPENDENT_TEST_REPORT_R5.md](experiments/INDEPENDENT_TEST_REPORT_R5.md).

**Round 4 (2026-12-18).**
- **Setup.** A new benchmark was reserved before any round-4 work: VitalDB Arrhythmia, 473 surgical
  patients, lead II, intraoperative, Korea.
- **Experiments.** Eight controlled experiments ran on development data. None passed the frozen
  selection rule, so the round-4 model stayed the round-3 model. Files were unchanged.
- **Single valid run on the new benchmark:**
  - V recall **91.2 %**, which meets the target;
  - S recall outside AF only **47.9 %**;
  - **36.6 %** of beats in AF are falsely called S;
  - the review flag catches 75.5 % of abnormal beats;
  - 1 of 5 targets met.
- **Disclosure.** A first run was invalid because of a timebase bug in our loader. It is disclosed in
  [experiments/INDEPENDENT_TEST_REPORT_R4.md](experiments/INDEPENDENT_TEST_REPORT_R4.md).
- **Main findings** (in [research/RESEARCH_REPORT_R4.md](research/RESEARCH_REPORT_R4.md)):
  - a train/serve fiducial mismatch;
  - noise-driven false V;
  - AF read as prematurity.

The round-3 summary below describes the benchmarks of the model that round 5 builds on.

**Round 3 (deployed until round 5).** Two new benchmarks were reserved before any round-3 experiment. Each was
run once after the model was frozen.
- **European ST-T database** (79 subjects, chest and MLIII leads the model never saw):
  - S recall **80.0 %**, V recall **93.0 %**;
  - the review flag catches **98.8 %** of abnormal beats at a 7 % review load;
  - calibration error falls from 0.056 (round 2) to 0.016;
  - all three original targets are met on point estimates, but S precision is only 8.7 %.
- **Long-Term AF database** (84 recordings of about 24 h):
  - round 3 is no better than round 2;
  - V recall is **72.2 %**, which misses the 77.7 % target;
  - 30 % of beats inside atrial fibrillation are falsely called S;
  - one calibration metric (decided-class ECE) gets worse.
- **Round 2** results on INCART (S recall 95.2 %) and on the brief's MIT-BIH DS2 test set (S recall 23.4 %, target missed) stand. Those sets are used up and were not re-scored.
- Sustained supraventricular rhythms and AF remain unsolved.

Scientifically the project is **incomplete**. Details are in
[experiments/INDEPENDENT_TEST_REPORT_R3.md](experiments/INDEPENDENT_TEST_REPORT_R3.md).

## The problem — and the trap
Doctors and wearables produce far more ECG than people can read. A triage tool should send the
few beats that matter to a human. Data: [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/)
(48 half-hour Holter records, 47 patients, cardiologist beat labels).

**The trap.** Beats from the same patient look alike. If beats are split randomly, the same
patients sit in both training and test, and the model looks near-perfect. We measured this with the
*same* model and features (`scripts/trap_demo.py`):

| Split (same LightGBM, same features) | patients in both train & test | accuracy | S recall | V recall |
|---|---|---|---|---|
| Random beat split (**wrong**) | 44 | 0.993 | 0.95 | 0.99 |
| Inter-patient DS1 → DS2 (**right**) | 0 | 0.936 | 0.11 | 0.96 |

**How we avoid it.**
- Every split is by patient.
- All choices (features, model, class weights, temperature, review threshold, detector settings)
  are made with patient-grouped cross-validation on development patients only.
- Paced records (102/104/107/217) are excluded.
- We report minority-class recall, not accuracy: calling every beat "normal" already scores 87–89 %.

### Data roles (round 2, logged in `planning/DECISION_LOG.md` before any round-2 experiment)
| Data | Patients | Role |
|---|---|---|
| MIT-BIH DS1 | 22 | development (train + grouped CV) |
| MIT-BIH Supraventricular Arrhythmia DB (svdb) | 78 | development (was round-1's external test; moved, logged) |
| MIT-BIH AF DB (afdb), RR + rhythm labels only | 25 | training data for the RR-only AF rhythm model |
| **INCART** 12-lead DB, lead II | 75 records / 32 patients | **fresh final benchmark** — reserved, first and only look after freezing |
| MIT-BIH DS2 | 22 | standard benchmark. Inspected in round 1, so it is a *previously inspected holdout*. Not used for any round-2 decision; this is its 3rd look |

## Approach
This section describes the round-2 design. Round 3 adds the changes listed under [Round 3](#round-3-deployed-until-round-5): context features, decoupled calibration and τ = 0.94. Round 5 adds the ATR and PDEV window blocks (τ = 0.95).

```
ECG (any fs) → resample 360 Hz → 0.5–40 Hz band-pass → QRS detector (Pan-Tompkins-style)
  → per-beat features (+ RR-only AF probability, round-3 context) → LightGBM + 1-D CNN
  → decision (balanced argmax) + shown probabilities (vector scaling) → review flag
```
- **Beat detector.** 5–20 Hz band, smoothed |derivative| envelope, adaptive threshold, search-back,
  T-wave/duplicate rejection and a signal-peak-level check. DS2: Se 99.91 %, +P 99.02 %.
- **Per-beat features.** All are label-free and computed only from the uploaded segment:
  - RR intervals and ratios.
  - Beat-shape scalars and a 42-point downsampled beat.
  - Record-normalised features (each beat compared with the segment's own median beat).
  - **Round-2 rhythm context:** each beat's RR compared with the *upper* quantiles (q75/q90) of the
    surrounding ±32 beats, the share of short beats nearby, RR spread and wide-window irregularity.
    Comparing with the median fails when premature beats are the majority.
- **AF rhythm model.** A LightGBM trained on afdb (an independent database) using only scale-free
  RR irregularity. It gives every beat a p(AF).
  - Version 1 also used absolute RR and learnt "fast = AF": p(AF) ≈ 1 inside a regular
    supraventricular tachycardia. That would have suppressed real S beats, so it was replaced.
  - Version 2 AUC: afdb grouped CV 0.972, DS1 rhythm labels 0.960.
- **Classifier.** Average of:
  1. **LightGBM** (15 leaves, 400 trees) on all features + rhythm context + p(AF).
  2. **Hybrid 1-D CNN** (33 k parameters) over a 0.7 s beat window, plus RR/rhythm/p(AF) side inputs.
     It is served with a numpy forward pass, so no torch is needed at runtime.

  Both are trained on all 100 development patients.
- **Class imbalance.** Inverse-frequency ("balanced") class weights. The CNN keeps 30 % of N training
  beats and all others.
- **Calibration.** Temperature scaling fit on development out-of-fold predictions (T = 0.795).
- **Triage rule.** A beat needs review if its predicted class ≠ N **or** confidence < τ. τ = 0.68 is the
  smallest value with ≥ 90 % abnormal-beat (S+V+F) capture on development OOF. It is adjustable in the app.
- **Optional AF gate (app toggle, off by default).** Withholds S calls where p(AF) > 0.9; the beats
  stay flagged. On development patients it cut false S in AF from 19 % to 6 % of beats but lost
  ~11 % of real S beats, so it is not the default.

**Model selection.** 14 round-2 configurations + 5 ensembles were compared with patient-grouped
5-fold CV over the 100 development patients (3 seeds). The selection rule was frozen before any
round-2 result: mean macro-F1 over the DS1 and svdb strata, with constraints V recall ≥ 0.85,
S precision ≥ 0.20 and ECE ≤ 0.05; ties ≤ 0.01 are broken by S recall on high-S-prevalence
patients. Report: [experiments/EXPERIMENT_REPORT_R2.md](experiments/EXPERIMENT_REPORT_R2.md).

## Round 3 (deployed until round 5)
**Development changes**, all selected by a rule frozen before experiments
([ROUND3_PROTOCOL](project_memory/ROUND3_PROTOCOL.md), [report](experiments/EXPERIMENT_REPORT_R3.md)):
- **Decision and display decoupled.**
  - The class decision is the argmax of the class-balanced LightGBM + CNN ensemble.
  - The shown probabilities come from vector scaling fit on development patients. Development decided-class ECE: 0.034 → 0.006.
  - τ = 0.94 is chosen on development out-of-fold predictions.
- **9 neighbour-beat context features** (RR and template correlation of beats i±1/i±2, before/after
  RR medians, short-RR run length) in the LightGBM. The CNN is the round-2 CNN, unchanged.
  - The gain is marginal: score +0.005, the rule's minimum.
- **Rejected** (negative results are kept in the report):
  - P-wave morphology features (raise false S in AF);
  - P-derived context;
  - a hierarchical N/abnormal → S/V/F classifier;
  - a bidirectional GRU over beat sequences;
  - four calibration variants.

**Locked benchmarks.** Each was run once, on reference beats. Values in %; CIs resample subjects.

| | European ST-T: round 3 | round 2 | Long-Term AF: round 3 | round 2 |
|---|---|---|---|---|
| S recall [95 % CI] | **80.0** [70.9–92.1] | 76.7 | 88.9 [83.6–93.3] | 88.9 |
| S precision | 8.7 | 6.5 | 7.5 (63.6 outside AF) | 7.5 |
| V recall [95 % CI] | 93.0 [85.3–97.4] | 95.0 | 72.2 [64.1–81.1] | 73.0 |
| macro-F1 (N,S,V) | 61.7 | 59.7 | 49.4 | 48.8 |
| review flag: caught / sent | 98.8 / 7.1 | 97.9 / 7.6 | 98.8 / 37.1 | 98.3 / 36.2 |
| decided-class calibration error | **0.016** | 0.056 | 0.083 | 0.064 |

Scripts: `python -m scripts.final_eval_r3 edb|ltafdb`. Raw results: `results/final_r3_*.json`.

## Round 2 results on held-out patients (round-2 model)
Every number below was computed **once**, after the model was frozen (commit `67d26fd`), by
`python -m scripts.final_eval_r2 incart|ds2`. Values are in %. Baselines B1r/B2r are fit on the same 100
development patients. Round 1 = the previous model (DS1-trained), kept in `models/round1`.

### INCART — fresh benchmark (75 records, 175,874 beats; S 1,960, V 20,013)
| Model | S recall | S precision | V recall | V precision | F recall | macro-F1 (N,S,V) | accuracy | ECE |
|---|---|---|---|---|---|---|---|---|
| B0 always 'normal' | 0.0 | – | 0.0 | – | 0.0 | 31.1 | 87.4 | 0.126 |
| B1r logistic regression, RR | 57.2 | 5.4 | 58.6 | 91.6 | 7.3 | 56.0 | 74.4 | 0.196 |
| B2r linear, RR + morphology | 93.8 | 13.5 | 68.0 | 92.9 | 39.7 | 64.0 | 80.5 | 0.054 |
| RhythmCheck round 1 | 91.7 | 16.9 | 91.6 | 86.2 | 48.9 | 70.6 | 89.5 | 0.037 |
| **RhythmCheck round 2** | **95.2** | **27.7** | 89.3 | **94.7** | 43.4 | **77.5** | **95.0** | 0.053 |
| round 2 + own beat detector | 95.0 | 22.2 | 85.1 | 88.9 | – | 73.2 | – | – |

- 95 % CI (resampling records; records share patients, so the CI is too narrow):
  - S recall 86–98 %
  - V recall 85–94 %
  - macro-F1 69–84 %
- Average precision: S 0.83 (round 1 0.77, B2r 0.53); V 0.98.
- **Review flag** at τ = 0.68: catches **98.5 %** of abnormal beats (S 99.6 %, V 98.7 %) and sends
  **22.9 %** of beats to review.
- Beat detector: Se 99.85 %, +P 97.95 %.

### MIT-BIH DS2 — standard benchmark, previously inspected (22 patients, 49,712 beats; S 1,837, V 3,221)
| Model | S recall | S precision | V recall | V precision | F recall | macro-F1 (N,S,V) | accuracy | ECE |
|---|---|---|---|---|---|---|---|---|
| B0 always 'normal' | 0.0 | – | 0.0 | – | 0.0 | 31.4 | 89.0 | 0.110 |
| B1r logistic regression, RR | 24.7 | 11.7 | 51.7 | 82.4 | 34.0 | 56.4 | 79.3 | 0.241 |
| B2r linear, RR + morphology | **34.4** | **15.8** | 72.0 | **94.7** | 20.6 | 63.5 | 76.8 | 0.089 |
| RhythmCheck round 1 | 20.8 | 10.3 | 93.7 | 82.7 | **44.3** | 64.7 | 86.2 | **0.020** |
| **RhythmCheck round 2** | 23.4 | 14.3 | **95.7** | 91.1 | 16.5 | **68.4** | **89.1** | 0.076 |
| round 2 + own beat detector | 22.4 | 13.4 | 96.1 | 91.1 | – | 68.1 | – | – |

- 95 % CI by resampling patients:
  - S recall 7–93 % (the width is record 232)
  - V recall 90–98 %
  - macro-F1 63–75 %
- **Record 232** (S-dominant, 1,382 of 1,837 S beats): S recall 2.7 %. Other 21 patients: **86.2 %**
  (round 1: 69 %).
- **Review flag** at τ = 0.68: catches 76.3 % of abnormal beats (S 42.4 %, V 99.9 %) and sends 28.7 % of
  beats to review (round 1: 72 % at 18 %).
- False S alarms in atrial fibrillation: 21.3 % of non-S beats in AF are called S (round 1 23.2 %).
- Published reference (de Chazal 2004): S 75.9 % recall / 38.5 % precision, V 77.7 / 81.9.
  **We beat it on V and remain far below it on S.**

<img src="results/figures/r2_incart_confusion.png" width="340"> <img src="results/figures/r2_ds2_confusion.png" width="340">
<img src="results/figures/r2_incart_pr.png" width="680">

### Robustness to real noise (stretch goal, DS2 first 10 min per record)
| Condition | detector Se | detector +P | V recall | V precision | S recall | review capture | review load |
|---|---|---|---|---|---|---|---|
| clean | 99.9 | 99.4 | 96.5 | 92.1 | 11.3 | 75.8 | 27.2 |
| bw 0 dB | 99.9 | 99.4 | 96.2 | 91.9 | 11.1 | 75.7 | 26.6 |
| ma 12 dB | 99.9 | 99.0 | 96.2 | 92.6 | 11.1 | 74.9 | 24.5 |
| ma 6 dB | 99.8 | 96.2 | 96.2 | 89.4 | 12.7 | 74.5 | 24.8 |
| ma 0 dB | 99.8 | 83.9 | 96.1 | 67.9 | 13.9 | 75.6 | 33.9 |

- Baseline wander is harmless.
- Strong muscle artefact (0 dB) still makes the detector invent beats (+P 84 %).
- V recall now holds at 96 % (round 1: 81 %), and V precision drops less (68 % vs 57 %).
- The noise excerpts contain few S beats; S numbers here are dominated by record 232.
- Full table: `results/noise_eval.json`. Round 1: `results/round1/`.

### Speed (laptop CPU, no GPU)
- Load: 3.5 s.
- 60-s ECG: 0.1 s.
- 30-min Holter record: 2.5 s, 156 MB peak.
- Torch is not loaded at serve time.

## How to run (3 commands)
```bash
pip install -r requirements.txt
python scripts/download_data.py      # MIT-BIH + noise records (~110 MB; only needed to retrain/evaluate)
streamlit run app.py                 # trained models and demo records are in the repo
```
Full reproduction: about 3 h on a 12-thread CPU, no GPU. Training needs `pip install torch`.
```bash
python scripts/download_data.py --external --extra afdb incartdb   # svdb, afdb (RR only), INCART (~830 MB)
python -m scripts.build_dataset && python -m scripts.build_pool mitdb && python -m scripts.build_pool svdb
python -m scripts.train_af                                          # RR-only AF model (afdb)
python -m scripts.experiments_r2 R0_lgbmreg_invirreg_ds1 R1_lgbmreg_invirreg_pool R5_lgbm_invrhythmaf_pool R6_lgbm_allrhythmaf_pool C2_cnn_rhythmaf_pool   # all: CONFIGS in the script
python -m scripts.ensemble_r2 R6_lgbm_allrhythmaf_pool C2_cnn_rhythmaf_pool
python -m scripts.train_final_r2 R6_lgbm_allrhythmaf_pool C2_cnn_rhythmaf_pool
python -m scripts.final_eval_r2 incart && python -m scripts.final_eval_r2 ds2 && python -m scripts.noise_eval
python -m pytest -q
```
Round-1 pipeline (DS1-only): `scripts/experiments.py`, `train_final.py`, `evaluate.py` (see git history).

## Deploy (free)
**Streamlit Community Cloud:**
1. Sign in at share.streamlit.io with GitHub.
2. Choose *Create app* → this repo, branch `main`, file `app.py`, Python 3.12 → *Deploy*.

The runtime needs only `requirements.txt` (no torch); models and demo files are in the repo.
**Hugging Face Spaces** also works (a Streamlit Space pointing at `app.py`).

## What failed
**Round 3:**
1. **Sustained / non-premature S is still not recovered.** High-S development recall stays at 0.30–0.35 for
   every feature family and architecture tried, including P-wave features, context features and a GRU.
2. **AF false S is unchanged** on the Long-Term AF benchmark (30 % of non-S beats in AF). P-wave features
   made it worse in development, because f-waves look like abnormal P waves.
3. **V recall on 24-h AF Holter recordings is 72 %**, below target, with 27 of 81 records under 50 %.
4. **Decided-class calibration regressed on the AF benchmark** (0.064 → 0.083), while Brier and log
   loss improved strongly. Not retuned.
5. **F recall is about 19 %** on the European ST-T DB. Development data cannot measure cross-patient F
   recall, because 85 % of F beats come from one patient.
6. The development gain of the selected model is at the rule's margin (+0.005).

**Round 2** (most important first). Evidence: `verification/ADVERSARIAL_REVIEW.md`, `experiments/EXPERIMENT_REPORT_R2.md`.

1. **S recall on DS2 is still 23.4 % (target 75.9 %).** Record 232 is almost entirely missed (2.7 %).
   - In development, the closest patients (svdb 865: sustained SVT runs of up to 665 beats; 861: S beats
     with wide, V-like QRS; 822: S beats that are barely premature) also stayed below 40 %.
   - RR context and rhythm features did not fix them: from RR alone, a sustained ectopic rhythm looks
     like sinus rhythm.
   - Fixing it needs P-wave analysis or rhythm-onset modelling, which we did not build.
   - We did not tune on DS2.
2. **On DS2, the simple B2r baseline beats the model on S recall (34 % vs 23 %) and S average
   precision.** The model wins on macro-F1, V and accuracy.
3. **Calibration got worse.**
   - Round-1 ECE on DS2 was 0.020; round 2 is 0.076 (INCART 0.053).
   - The temperature (T = 0.795) was fit on development patients that include svdb, so it sharpens
     probabilities more than DS2 and INCART support.
   - Not retuned on the test sets.
4. **Fusion (F) recall collapsed on DS2** (44 % → 17 %). F is 0.2 % of the training beats and was
   not part of the selection score.
5. **Review load rose**: 29 % of DS2 beats are flagged (round 1: 18 %). τ rose from 0.30 to 0.68
   to keep 90 % capture on development patients.
6. **AF false alarms barely moved** (DS2 23 % → 21 %; INCART 17 % → 14 %).
   - The p(AF) feature, used softly, changed little.
   - A hard AF gate helped AF but removed 11 % of real S beats in development, so it is an opt-in toggle.
   - RR-based AF detection cannot tell AF from very frequent ectopy, which is a known limitation in the literature.
   - Filtering out ectopic intervals halved AF sensitivity, so it was rejected.
7. **AF model v1 learnt "fast = AF"** from absolute RR and would have suppressed SVT beats. Caught on a
   development patient; replaced by scale-free inputs.
8. **The CNN alone got worse with more data in our setup** (C1 macro-F1 0.71 vs LightGBM 0.76), and
   CNN C2 failed the V-recall constraint on its own. It is only useful in the ensemble.
9. Round-1 items still true: an F/Q class is not learnable at this size; strong muscle noise invents
   beats; one detector fix in round 1 was prompted by a DS2 observation (labelled as such).

## Limitations
See the **Limitations / model card** tab in the app ([MODEL_CARD.md](MODEL_CARD.md)).

## Repository map
| Path | What |
|---|---|
| `app.py` | Streamlit web app (analyze, results, model card) |
| `rhythmcheck/` | library: `data`, `dsp` (filter, detector, signal quality), `features` (incl. rhythm context), `model`, `pipeline`, `io`, `metrics` |
| `scripts/` | download, caches, round-2 experiments/ensembles/final training/evaluation, AF model, noise test, trap demo; round-1 scripts kept |
| `models/` | deployed round-5 model, kept through round 7 (LightGBM text with ATR/PDEV blocks, CNN numpy weights, AF model, vector calibrator, τ); `models/round3/`, `models/round2/`, `models/round1/` previous models |
| `demo/` | 60 s excerpts of DS2 records with reference labels |
| `results/` | dev-CV tables (`cv_r2.json`, `cv_r3.json`), final evaluations (`final_r2_*.json`, `final_r3_*.json`), figures; round 1 files kept |
| `research/`, `planning/`, `experiments/`, `verification/`, `project_memory/` | research reports, protocol and decision log, task ledger, experiment and verification records, persistent memory |
| `tests/` | unit, end-to-end, app and protocol tests (`pytest`) |

## Data and licences
- Every database is from PhysioNet and is **not redistributed here**; `scripts/download_data.py` fetches it.
  - MIT-BIH Arrhythmia, Supraventricular Arrhythmia, AF and Noise Stress Test DBs: ODC Attribution
    License v1.0.
  - INCART: Open Data Commons Attribution v1.0 (PhysioNet).
  - European ST-T and Long-Term AF DBs (round-3 benchmarks): ODC Attribution License v1.0.
- The repo contains 60-s demo excerpts of 6 MIT-BIH records, which the ODC-By licence permits with
  attribution, and trained model weights.

## AI-use disclosure
*Draft for the author to review and edit — it describes the tooling, not the author's own role.*
Built with **Claude Code (Claude Opus 5.5)** as an AI pair-programmer. The assistant:
- searched the literature and drafted `research/` and `planning/`;
- wrote the first drafts of all code;
- ran the experiments and proposed fixes;
- drafted this README and the model card.

Protocol decisions are recorded in `planning/DECISION_LOG.md` with their timing: the DS1/DS2 split,
reserving INCART before round 2 and the European ST-T / Long-Term AF DBs before round 3, freezing the selection rules, and not tuning on test sets. All
numbers come from scripts in this repository.

## Credits
- Moody GB, Mark RG: MIT-BIH databases (PhysioNet).
- Greenwald SD: MIT-BIH Supraventricular Arrhythmia DB.
- St Petersburg Institute of Cardiological Technics: INCART DB.
- Taddei A et al.: European ST-T Database. Petrutiu S, Sahakian AV, Swiryn S: Long-Term AF Database.
- Goldberger et al., PhysioBank/PhysioNet, Circulation 2000.
- Inter-patient split: de Chazal P, O'Dwyer M, Reilly RB, IEEE TBME 51(7), 2004.
