# Limitations & Model Card (round 2 model)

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
- its confidence is below τ = 0.68. τ was chosen on development patients so that ≥ 90 % of abnormal
  beats are flagged, and the user can change it.

## Model
- **Classifier.** Average of a LightGBM model and a small 1-D CNN, then temperature scaling (T = 0.795).
- **Inputs.** Per-beat waveform and RR, rhythm-context and record-normalised features, plus p(AF)
  from an RR-only rhythm model.
- **Round 1 model.** Kept in `models/round1` for comparison.

## Training data
- **Development (training and model selection):** 100 patients.
  - 22 MIT-BIH Arrhythmia DS1 patients: lead MLII, 360 Hz, Boston 1975–79.
  - 78 MIT-BIH Supraventricular Arrhythmia DB patients: 128 Hz, unspecified lead.
- **AF rhythm model:** MIT-BIH AF DB (25 patients, RR intervals only).
- **Not used for any decision:**
  - INCART: 32 patients, St Petersburg, lead II, 257 Hz.
  - MIT-BIH DS2: 22 patients.

## Performance on unseen patients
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
  called S. The app shows an irregular-rhythm warning, and an optional toggle can withhold S calls
  there, which also loses about 1 in 9 real S beats.
- **Calibration is worse than round 1** (DS2 ECE 0.020 → 0.076). The model is somewhat
  over-confident on new hospitals.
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
