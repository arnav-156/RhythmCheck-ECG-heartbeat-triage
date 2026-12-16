# Limitations & Model Card

> **RhythmCheck is a research demo, not a diagnostic tool.** It is not cleared or validated for
> clinical use. Do not use it to diagnose, treat, or rule out any condition. If you have symptoms,
> contact a clinician or emergency services.

## What it does
Single-lead ECG → detects heartbeats → assigns each beat one of the five ANSI/AAMI EC57 classes
→ shows a calibrated confidence and a **needs human review** flag.

| Class | Meaning | Examples (MIT-BIH symbols) |
|---|---|---|
| N | normal / bundle-branch-block beats | N, L, R, e, j |
| S | supraventricular ectopic | A, a, J, S |
| V | ventricular ectopic | V, E |
| F | fusion of ventricular + normal | F |
| Q | unclassifiable / other | Q, f, / |

A beat is flagged for review if the model predicts anything other than N, **or** its confidence
is below the review threshold τ (default chosen on training patients so ≥ 90 % of abnormal beats
are flagged).

## Training data
MIT-BIH Arrhythmia Database (PhysioNet), lead MLII, 360 Hz. Trained on the 22 DS1 patients of
the inter-patient split (de Chazal et al. 2004). Evaluated once on 22 different patients (DS2).
47 subjects recorded 1975–1979 at Beth Israel Hospital, Boston; ambulatory Holter recordings.

## Performance on unseen patients (DS2, 22 patients, 49,712 beats)
| Class | Recall (Se) | Precision (+P) | Test beats |
|---|---|---|---|
| N | 88.8 % | 96.3 % | 44259 |
| S | 20.8 % | 10.3 % | 1837 |
| V | 93.7 % | 82.7 % | 3221 |
| F | 44.3 % | 11.5 % | 388 |
| Q | 14.3 % | 2.9 % | 7 |

- **V (ventricular) beats are found reliably**: recall 93.7 % (95 % CI over patients
  86–97 %).
- **S (supraventricular) beats are mostly missed**: recall 20.8 %, CI
  9–87 %. One patient (record 232, 75 % of
  all test S beats) has S beats as the dominant rhythm, which our features cannot handle; in
  the other patients S recall is 69 %.
- **Review flag** (default τ = 0.3) catches 72.0 % of
  abnormal beats (V 99.6 %, S 28.0 %) and sends
  17.9 % of beats to review.
- **Calibration**: expected calibration error 0.020 on unseen patients (top-label);
  confidence is reliable *on average*, but can be confidently wrong for an individual patient
  (e.g. record 232).
- **Beat detection**: sensitivity 99.9 %, positive predictivity
  99.0 % on DS2.

## External database and noise
- On a different database (MIT-BIH Supraventricular Arrhythmia DB, 78 patients, 128 Hz) the
  same model reaches S recall 66.0 % (precision 39.8 %) and V recall
  83.4 % (precision 77.2 %).
- Baseline wander does not matter; strong muscle artefact (≤ 6 dB SNR) causes invented beats
  and false V alarms. Isolated spikes are not detected as noise.

## When it is likely to be wrong
- **Supraventricular (S) beats are the weakest class.** They look like normal beats; the model
  relies mainly on prematurity (RR interval vs. the local rhythm). Expect many missed S beats in
  some patients and false S alarms in irregular rhythms.
- **Atrial fibrillation / very irregular rhythms**: prematurity cues break down; normal beats in
  AF may be flagged as S, and S beats inside AF are not meaningful.
- **Fusion (F) and Q beats**: very few examples (F ≈ 400 per half of the data, Q ≈ 8); treat these
  predictions as unreliable.
- **Leads other than MLII / lead II**, chest leads, inverted leads: the model has only seen MLII.
- **Paced rhythms**: paced records were excluded from training and testing — results on pacemaker
  ECGs are meaningless.
- **Wearable / single-lead consumer devices**: different electrode placement, sampling rate and
  filtering than the 1970s Holter tapes; not tested.
- **Noise**: heavy muscle artefact or electrode motion makes the beat detector miss or invent
  beats; see the noise-robustness results. Short segments (< 30 s) give unstable "typical beat"
  and rhythm baselines, which several features depend on.
- **Children, rare arrhythmias, populations not represented** in 47 adult subjects from one
  hospital in the 1970s.
- **Confidence is calibrated on average, not per patient**: on a new patient the model can be
  confidently wrong. The confidence is not a probability of disease.

## What it cannot do
Diagnose rhythms or conditions (AF, VT, heart block, ischaemia, QT prolongation…), interpret
12-lead ECGs, measure intervals clinically, or replace a cardiologist reading the full trace.

## Data handling
Uploaded files are processed in memory for the current session and are not stored by the app.
(Your hosting provider may keep standard request logs.)

## Ethics & intended use
Intended for education and research on heartbeat-triage methods. Main risks: false reassurance
(missed abnormal beats) and alarm fatigue (false flags). The design favours flagging (sensitivity)
over silence, and every flag is a request for human review, never a diagnosis.
