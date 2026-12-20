# Limitations & Model Card (round 5 model, S2; still deployed after round 8)

> **Round 8 summary.** Three gates for signal without a readable ECG were tested; none passed the frozen rule, so the model is
> unchanged and **the removed-electrode defect below is still open**. S2, run once on new data:
> - **Long-Term ST DB** (69 people): V recall 88.0 % (82.7–94.0), S recall 90.4 % (80.6–96.3), V precision 30.3 % (12.9–58.7), 96
>   V calls per hour not on a V label (38–176).
> - **CinC 2017** (hand-held, 9 to 60 s): 345 V calls per hour in recordings labelled normal, 3,121 in noisy ones. Short
>   hand-held recordings are a weak spot: touch and motion artefact is often named V.
> - **New about the defect:** dead signal also spoils the *readable* part of the same recording. With 70 % dead, V recall in the rest
>   fell from 95 % to 68–78 % (development data). Cut dead stretches out before upload.
>
> Report: `experiments/INDEPENDENT_TEST_REPORT_R8.md`.

> **Round 7 summary.** No candidate passed the frozen rule, so the model is unchanged. S2 **missed all three** external
> targets, run once, end to end:
> - **V recall** (CPSC 2020, 10 patients): 91.5 %, CI 58.3–97.2. One patient with 3,325 V beats: 42.7 %.
> - **False V calls:** 216 per hour (CPSC 2020), 173 in clean signal and over 1,000 in noise.
> - **Beats in AF called S** (IRIDIA-AF, 50 patients with AF): 25.5 % (21.9–29.5), and 63.3 % within 10 beats of an AF
>   start or end.
>
> **Known defect: removed electrodes.** When a lead comes off during a recording, the detector finds "beats" in the
> residual signal and S2 calls about 40 % of them V. The app warns that part of the recording is flat, but does not mark
> these beats. In healthy people (nsrdb) this raises false V from 5.4 to 65.6 per hour. Cut such stretches from a
> recording before upload.
>
> Report: `experiments/INDEPENDENT_TEST_REPORT_R7.md`.

> **Round 6 summary.** No candidate passed the frozen rule, so the model is unchanged.
>
> **First beat-level test of S2, run once on Icentia11k** (800 subjects, ambulatory patch;
> subject-bootstrap 95 % CI):
> - S recall outside AF 85.0 % (75.3–92.6), precision 32.6 %;
> - V recall 80.7 % (73.8–86.6), precision 40.2 %;
> - review capture 98.9 %, decision-ECE 0.020.
>
> **AF beats falsely called S:** 25.6 % (Icentia) and 29.5 % (CPSC 2021), target ≤ 20 % missed.
>
> **Long Holter, end to end:** 480 false V calls per hour against about 21 true V per hour, mostly in noise
> and unclassifiable stretches. Every call needs human review.
>
> Report: `experiments/INDEPENDENT_TEST_REPORT_R6.md`.
>
> **Missing-data policy (round 6).**
> - Missing samples (NaN/inf) are kept as gaps and linearly interpolated for analysis.
> - The app warns with the missing percentage.
> - Every beat whose RR interval or analysis window touches a gap is flagged **needs human review**,
>   with the reason "missing samples …". Such a beat is never shown as a confident normal.
> - Uploads with more than 5 % missing samples are rejected.

> **Round 5 summary.** The deployed model is S2: the round-3 model plus two per-upload window blocks.
> - **ATR:** atrial organisation.
> - **PDEV:** P-region deviation from the record's own sinus-P template.
>
> **Development gain** (patient-grouped CV only): +0.006 macro-F1; DS1 S recall 64.7 → 68.1 %.
>
> **External results:**
> - The beat-level benchmark (MGH/MF) failed its pre-declared data-validity check and was not run, so
>   no new external S/V result exists. The round-4 and round-3 benchmark sections below were measured
>   on the round-3 model.
> - On SHDB-AF (98 Holter records, run once), 24.7 % of AF beats are falsely called S (round 3:
>   26.5 %; target ≤ 20 % missed).
>
> The round-3 model is archived in `models/round3/`.

> **RhythmCheck is a research demo, not a diagnostic tool.** It is not a medical device, has no
> regulatory clearance and is not clinically validated. Do not use it to diagnose, treat, or rule out
> any condition. If you have symptoms, contact a clinician or emergency services.

## What it does
Single-lead ECG → detects heartbeats → assigns each beat one of the five ANSI/AAMI EC57 classes
→ shows a calibrated confidence and a **needs human review** flag. It also warns about noise,
flat lead, impulse spikes and irregular (AF-like) rhythm.

| Class | Meaning | Examples (MIT-BIH symbols) |
|---|---|---|
| N | normal / bundle-branch-block beats | N, L, R, e, j |
| S | supraventricular ectopic | A, a, J, S |
| V | ventricular ectopic | V, E |
| F | fusion of ventricular + normal | F |
| Q | unclassifiable / other | Q, f, / |

A beat is flagged for review if:
- the model predicts anything other than N, **or**
- the shown confidence of the decided class is below τ = 0.95 (round 3: 0.94). τ was chosen on development patients
  so that ≥ 90 % of abnormal beats are flagged in every CV seed, and the user can change it.

## Model
- **Classifier (round 3, extended in round 5).**
  - The class decision is the average of a LightGBM model and a small 1-D CNN (the round-2 CNN, unchanged).
  - The LightGBM adds 9 neighbour-beat RR/template context features.
  - Displayed probabilities come from vector scaling fit on development patients. This fixes calibration without changing the decisions.
  - **Round 5:** the LightGBM also receives two window blocks, computed per upload:
    - ATR (3 features): atrial organisation over 17 and 65 beats;
    - PDEV (2 features): P-region correlation and residual against the median P of the record's
      regular-RR beats.
- **Inputs.** Per-beat waveform and RR, rhythm-context and record-normalised features, plus p(AF)
  from an RR-only rhythm model.
- **Earlier models.** Round 1 and round 2 are kept in `models/round1` and `models/round2` for comparison.

## Training data
- **Development (training and model selection):** 100 patients.
  - 22 MIT-BIH Arrhythmia DS1 patients: lead MLII, 360 Hz, Boston 1975–79.
  - 78 MIT-BIH Supraventricular Arrhythmia DB patients: 128 Hz, unspecified lead.
- **AF rhythm model:** MIT-BIH AF DB (25 patients, RR intervals only).
- **Not used for any decision:**
  - INCART: 32 patients, St Petersburg, lead II, 257 Hz.
  - MIT-BIH DS2: 22 patients.
  - Round 5: SHDB-AF (final test only) and MGH/MF (reserved, failed its validity check, never run).

## Performance on unseen patients: round 5 (SHDB-AF, rhythm-level, run once)
| | Round 5 (S2) | Round 3 | Round 2 | Target |
|---|---|---|---|---|
| Beats in AF falsely called S | **24.7 %** | 26.5 % | 27.5 % | ≤ 20 %: missed |
| Beats in AF called V | 2.4 % | 2.2 % | 2.3 % | — |
| Non-AF beats called S | 5.0 % | 4.9 % | 5.0 % | — |

- **Data.** 98 records, 93 subjects, 2.65 M AF beats.
- **Confidence intervals.** None: they were pre-declared but not computed (disclosed as D-CI).
- **MGH/MF** (beat-level) is unusable: the detector against its reference beats reached only Se 97.8 %.

## Performance on unseen patients — round 4 benchmark (round-3 model; VitalDB Arrhythmia, 473 surgical patients)
- One valid run, on reference beats. A first run was invalid (loader timebase bug, disclosed in
  `experiments/INDEPENDENT_TEST_REPORT_R4.md`).
- Labels are harmonised to AAMI: AF-conducted beats are N.

| | Round 3/4 model | Round 2 | Target |
|---|---|---|---|
| S recall, outside AF [95 % CI] | 47.9 % [35.9, 61.5] | 48.0 % | 75.9 % — missed |
| S precision, outside AF | 58.1 % | 58.3 % | — |
| V recall [95 % CI] | **91.2 %** [87.3, 95.0] | 89.9 % | 77.7 % — met |
| V precision | 67.0 % (81.2 % on good-quality signal) | 66.5 % | — |
| Beats in AF falsely called S | **36.6 %** | 35.9 % | ≤ 20 % — missed |
| Review flag: caught / sent | 75.5 % / 22.8 % (S caught 61 %, V 99 %) | 75.9 % / 23.8 % | 90 % — missed |
| Decided-class calibration error | 0.066 (in AF 0.151) | 0.059 | 0.05 — missed |
| With the app's detector: S / V recall | 48.4 % / 80.9 % (precision 33.7 % / 31.2 %) | — | — |

- **S beats in an intraoperative setting are mostly missed.**
  - These include sinus-node dysfunction and multifocal atrial rhythms.
  - The linear RR + morphology baseline misses them equally.
- **AF false S calls are the largest known failure across four datasets.**

## Performance on unseen patients — round 3 (two locked benchmarks, each run once)
Reference beats. CIs resample subjects (edb) or records (ltafdb).

| | European ST-T DB (79 subjects, chest/MLIII leads) — round 3 / round 2 | Long-Term AF DB (84 × ~24 h, AF in 83) — round 3 / round 2 |
|---|---|---|
| S recall | **80.0 %** [70.9, 92.1] / 76.7 % | 88.9 % [83.6, 93.3] / 88.9 % |
| S precision | 8.7 % / 6.5 % | 7.5 % / 7.5 % (outside AF: 63.6 %) |
| V recall | 93.0 % [85.3, 97.4] / 95.0 % | **72.2 %** [64.1, 81.1] / 73.0 % |
| V precision | 56.7 % / 53.4 % | 34.9 % / 32.7 % |
| F recall | 18.9 % / 19.8 % | no F beats |
| macro-F1 (N,S,V) | 61.7 % / 59.7 % | 49.4 % / 48.8 % |
| non-S beats in AF called S | (1 AF record) | **30.3 %** / 30.3 % |
| Review flag: caught / sent to review | 98.8 % / 7.1 % | 98.8 % / 37.1 % |
| Calibration error, decided class | **0.016** / 0.056 | 0.083 / 0.064 (worse) |
| Brier score | 0.007 / 0.051 | 0.093 / 0.351 |

- **Round 3 is a modest improvement on new patients and leads, and no improvement in AF.**
  - V recall on 24-h AF Holter recordings misses the 77.7 % target.
  - About 30 % of beats inside AF are falsely called S.
- With the app's own beat detector, precision falls further:
  - ST-T DB: S 4.4 %, V 28.9 %;
  - AF DB: the detector adds 9 % false beats.
- Details: `experiments/INDEPENDENT_TEST_REPORT_R3.md`.

## Performance on unseen patients — round 2 model (INCART / DS2, used up by round 2)
| | INCART (fresh, 75 records) | MIT-BIH DS2 (22 patients) |
|---|---|---|
| S recall / precision | **95.2 % / 27.7 %** | **23.4 % / 14.3 %** |
| V recall / precision | 89.3 % / 94.7 % | 95.7 % / 91.1 % |
| F recall | 43.4 % | 16.5 % |
| macro-F1 (N,S,V) | 77.5 % | 68.4 % |
| Review flag: abnormal beats caught / beats sent to review | 98.5 % / 22.9 % | 76.3 % / 28.7 % |
| Calibration error (ECE) | 0.053 | 0.076 |

95 % CIs are in `results/final_r2_*.json`. They were computed by resampling records, so the INCART
CIs are too narrow: its 75 records come from 32 patients.

- **V (ventricular) beats are found reliably** on both benchmarks.
- **S (supraventricular) recall depends strongly on the patient.**
  - On DS2 one patient (record 232, 75 % of S beats) has S beats as the dominant rhythm; only 2.7 %
    of them are found. The other 21 patients reach 86 %.
  - Sustained ectopic rhythms (long SVT runs, ectopic atrial rhythm) look like normal rhythm to
    this model.
- **False S alarms in atrial fibrillation remain common.** On DS2, 21 % of non-S beats in AF are
  called S; on the round-3 Long-Term AF benchmark, 30 %. The app shows an irregular-rhythm warning, and an optional toggle can withhold S calls
  there, which also loses about 1 in 9 real S beats.
- **Calibration (round 3):** much better on the European ST-T DB (0.016). In long AF recordings the
  shown confidence of the decided class is off by 0.083 on average.
- **Beat detection:** sensitivity 99.9 % on both benchmarks; positive predictivity 99.0 % on DS2 and
  98.0 % on INCART.

## When it is likely to be wrong
- **S beats**:
  - sustained ectopic rhythms;
  - S beats that are not premature;
  - S beats with wide (aberrant) QRS, which tend to be called V;
  - S calls inside atrial fibrillation or very irregular rhythms.
- **Fusion (F) and Q beats**: few examples; treat as unreliable (F recall 17–43 %).
- **Leads**: trained on MLII and an unspecified Holter lead, and tested on lead II. Chest leads and
  inverted placements are not validated. In 12-lead WFDB uploads the app picks lead II.
- **Paced rhythms**: excluded from all data; results on pacemaker ECGs are meaningless.
- **Wearables / consumer devices**: different electrodes, sampling and filtering; not tested.
- **Noise**:
  - Strong muscle artefact makes the detector invent beats.
  - The app warns on high noise, flat segments and impulse spikes, but cannot catch every artefact.
- **Short segments** (< 30 s): rhythm-context and "typical beat" features are unstable.
- **Populations**: adults from Boston (1970s–80s) and St Petersburg Holter data. No children; rare
  arrhythmias are not represented.
- **Confidence is not a probability of disease**, and the model can be confidently wrong for a
  whole patient (record 232).

## What it cannot do
- Diagnose rhythms or conditions: AF, VT, heart block, ischaemia, QT prolongation, and so on.
  The AF signal is only a warning about S-label reliability.
- Interpret 12-lead ECGs.
- Measure intervals clinically.
- Replace a cardiologist reading the full trace.

## Data handling
Uploaded files are processed in memory for the current session and are not stored by the app.
Your hosting provider may keep standard request logs. Training databases are PhysioNet open data
(ODC-By 1.0) and are not redistributed, except for 60-s demo excerpts with attribution.

## Ethics & intended use
Intended for education and research on heartbeat-triage methods. Main risks:
- false reassurance (missed abnormal beats, above all S beats in sustained ectopic rhythms);
- alarm fatigue (false S alarms in AF; about a quarter of beats flagged).

Every flag is a request for human review, never a diagnosis.
