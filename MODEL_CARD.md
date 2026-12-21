# Model card: RhythmCheck S2 (final, project closed 2026-12-21)

> **RhythmCheck is a research demonstration, not a validated clinical diagnostic or screening system.** It is not a
> medical device, has no regulatory clearance and has not been clinically validated. Do not use it to diagnose, treat,
> screen for or rule out any condition. If you have symptoms, contact a clinician or emergency services.

The research programme closed after eight research rounds and a final audit. Full evidence:
`research/FINAL_PROJECT_CLOSURE_REPORT.md`. Earlier versions of this card are in git history (the last one at commit `8b3dd34`).

## 1. Model identity
| Item | Value |
|---|---|
| Name | S2 (round 5), deployed since commit `5b28f2a` (2026-12-18); unchanged through rounds 6, 7, 8 and the closure audit |
| `models/lgbm.txt` | SHA-256 `016ad3ee2940d1221d1dcdfd3eef60c9e896b1e6da669ca6ae0feb6217637359` |
| `models/cnn.npz` | SHA-256 `64e403aba8a019b011b2a2ba120331fd7141f4bc3dd6316ae2917be287875885` (round-2 weights) |
| `models/af_lgbm.txt` | SHA-256 `58fa5ecf13f4c83c6133c2c053c1a5f6f6b523090967903ed22e1de97531c21f` (round-2 AF model) |
| `models/predictor.json` | SHA-256 `dc8d48174ea256777bb4bb80c7719b7712c4e4b1b7ff27e045b528ae37fffd97` |
| Check | `python -m scripts.verify_closure_r9` (hashes, app loading path, output hashes; result in `results/r9/closure_checks.json`) |

## 2. Intended purpose
Education and research on heartbeat-triage methods: showing how a single-lead ECG can be split into beats, how each beat
can be given an AAMI class, and which beats a person should look at. Every flag is a request for human review, never a finding.

## 3. Prohibited or unsupported uses
- Diagnosis, treatment decisions, screening or triage of real patients, or reassurance that a recording is normal.
- Rhythm diagnosis (AF, VT, heart block, ischaemia, QT), 12-lead interpretation, interval measurement.
- Children, paced rhythms (paced records were excluded from all data), implanted devices.
- Recordings with a removed electrode, dropouts or heavy artefact, unless those stretches are cut out first.
- Any use that treats the confidence value as a probability of disease.

## 4. Architecture
- **Classifier:** average of two class-balanced members; decision = argmax of the mean.
  - LightGBM (round-3 configuration `A2_lgbm_all_ctxrr`): per-beat features, 9 neighbour-beat context features, p(AF),
    plus two window blocks added in round 5: ATR (3 atrial-organisation features over 17 and 65 beats) and PDEV
    (2 features: P-region correlation and residual against the record's regular-beat P template).
  - 1-D CNN (round-2 `C2_cnn_rhythmaf_pool`, 33 k parameters) over a 0.7-s beat window with RR, rhythm and p(AF) side
    inputs; served with a NumPy forward pass (no torch at runtime).
- **AF rhythm model:** LightGBM on scale-free RR irregularity only, trained on the MIT-BIH AF DB; gives each beat p(AF).
- **Shown confidence:** vector scaling fitted on development out-of-fold predictions. It changes the shown numbers,
  not the class decision.

## 5. Input requirements
- One ECG lead as CSV (one column, optional time column) or WFDB (`.hea` + `.dat`; lead MLII or II preferred).
- Sampling rate 100–2,000 Hz; length 8 s to 30 min in the app (longer WFDB records are cut to the first 30 min).
- Uploads with more than 5 % missing or non-numeric samples are rejected. The library returns no beats, with a
  message, for input shorter than one second or with no numeric samples.

## 6. Preprocessing
Resample to 360 Hz → 0.5–40 Hz zero-phase band-pass. Gaps (NaN/inf, up to 5 %) are linearly interpolated so the filters
can run; every beat whose RR interval or analysis window touches a gap is flagged for review with a reason.

## 7. Beat detection
Pan-Tompkins-style detector: 5–20 Hz band, smoothed |derivative| envelope, adaptive threshold, search-back, T-wave and
duplicate rejection, signal-peak-level check. Sensitivity 0.999 on development DS1 and 0.99 or more wherever it was
checked on an external set with beat annotations (MGH/MF failed at 0.978 and was not used; CinC 2017 has no beat
annotations, so it was not measurable there). It has no notion of a removed electrode and finds "beats" in
residual noise.

## 8. Classification labels (ANSI/AAMI EC57)
| Class | Meaning | MIT-BIH symbols |
|---|---|---|
| N | normal and bundle-branch-block beats | N, L, R, e, j |
| S | supraventricular ectopic | A, a, J, S |
| V | ventricular ectopic | V, E |
| F | fusion of ventricular and normal | F |
| Q | unclassifiable | Q, f, / |

## 9. Training data
- **Development (training and every model choice), 100 patients:** MIT-BIH Arrhythmia DS1 (22, MLII, 360 Hz) and the
  MIT-BIH Supraventricular Arrhythmia DB (78, 128 Hz). Patient-grouped 5-fold cross-validation, 3 seeds; never a beat-level split.
- **AF rhythm model:** MIT-BIH AF DB (25 patients, RR intervals and rhythm labels only).
- **Development-only checks (never S2 training rows):** Noise Holter DB, MIT-BIH Long-Term ECG DB, MIT-BIH Noise Stress Test DB.

## 10. Evaluation data
Thirteen external sets were each reserved before the round that used them and run once with a frozen model; MGH/MF
(failed its validity check) and BUT QDB (sealed) were reserved but never run. List, versions, roles and exclusions:
`project_memory/BENCHMARK_REGISTRY.md`. Since S2 was frozen it was run on SHDB-AF, Icentia11k, CPSC 2021, CPSC 2020,
IRIDIA-AF, nsrdb, Long-Term ST and CinC 2017.

## 11. Performance (S2 unless stated; 95 % intervals resample patients)
| Set | Mode | Result |
|---|---|---|
| Icentia11k, 800 people (round 6) | reference positions | S recall outside AF 85.0 % (75.3–92.6), precision 32.6 %; V recall 80.7 % (73.8–86.6), precision 40.2 %; review capture 98.9 % |
| Icentia11k (round 6) | end to end | V recall 79.3 %, precision 6.6 %; 480 false V calls per hour against 21 true V |
| Long-Term ST, 69 people (round 8) | end to end | V recall 88.0 % (82.7–94.0); S recall 90.4 % (80.6–96.3); V precision 30.3 % (12.9–58.7); 95.6 V calls per hour not on a labelled V beat (38.1–175.7), 82 % of them from 8 people |
| CPSC 2020, 10 people (round 7) | end to end | V recall 91.5 % (58.3–97.2); 216 V calls per hour not on a labelled V beat |
| nsrdb, 18 healthy (round 7) | end to end | 5.4 V calls per hour of labelled time; 65.6 per hour of all recorded time |
| CinC 2017, 8,528 recordings (round 8) | end to end | 345 V calls per hour in recordings labelled normal (recordings resampled; people not identified) |
| AF beats called S | reference positions | SHDB-AF 24.7 %; Icentia11k 25.6 %; CPSC 2021 29.5 %; IRIDIA-AF 25.5 %, 63.3 % within 10 beats of an AF boundary. Target ≤ 20 % missed everywhere |
| Round-3 model (predecessor) | reference positions | European ST-T S 80.0 %, V 93.0 %; VitalDB S outside AF 47.9 %, V 91.2 %; Long-Term AF V 72.2 % |

"Reference positions" scores the classifier at annotated beats; "end to end" runs the app's own detector, as a user would.
Development cross-validation only: macro-F1 +0.0056 over the round-3 model; DS1 S recall 68.1 %; S recall on
high-S-prevalence patients 34.2 %.

## 12. Calibration
Vector scaling on development out-of-fold predictions: decision-class calibration error 0.005–0.009 there (per seed) and
0.020 on Icentia11k. Calibration is worse in atrial fibrillation (predecessor model on VitalDB: 0.151 in AF). The
confidence is a model score, and the model can be confidently wrong for a whole patient.

## 13. Known limitations
- S beats in sustained ectopic rhythms, non-premature S beats and S beats with wide QRS (often called V).
- F and Q classes: few examples; F recall 17–43 %.
- Leads: trained on MLII and one Holter lead; chest leads were tested once (European ST-T, predecessor model) but are not validated.
- Short recordings (< 30 s): context features are unstable; hand-held recordings produce many V calls on artefact.

## 14. Patient generalisation
Results vary widely between people. Long-Term ST: 82 % of false V calls come from 8 of 69 people. CPSC 2020: one
patient with 3,325 V beats had V recall 42.7 %. MIT-BIH DS2: one patient's S beats (record 232) were almost all missed.
Small sets give wide intervals (CPSC 2020 V recall lower bound 58 %).

## 15. AF limitations
About a quarter of beats inside atrial fibrillation are called S, and about two thirds within 10 beats of an AF start
or end. RR irregularity cannot separate AF from very frequent ectopy. The irregular-rhythm warning and the optional
"withhold S in AF" toggle (off by default; loses about 1 in 9 real S beats) do not fix this.

## 16. Noise limitations
Muscle artefact makes the detector add beats, and the classifier often calls them V. The noise warning does not catch
every artefact. Event filters (round 7) and noise augmentation (round 6) did not pass their selection rules.

## 17. Electrode-off limitations
**RhythmCheck cannot tell when an electrode has come off.** It finds "beats" in residual signal and often calls them V
(nsrdb: about 40 % of such events). False events there also lower V recall in the readable rest of the recording
(development data). The flat-signal warning appears only for truly flat stretches and **does not remove or correct any
beat**. The round-8 validity gate in `rhythmcheck/validity.py` was rejected and is not used by the app; its accuracy on
independent data was never measured. Cut such stretches out before upload, and ignore any class shown where the trace
is flat, noise-like or shows no heartbeats.

## 18. Uncertainty and review behaviour
A beat is flagged **needs human review** if the decided class is not N or the shown confidence is below τ = 0.95
(user-adjustable). τ was chosen on development patients so that at least 90 % of abnormal beats are flagged. Review
load was 7–29 % of beats depending on the population (13.7 % on Long-Term ST). Gap-touching beats are always flagged.

## 19. Hardware and runtime
CPU only: NumPy, SciPy, LightGBM, Streamlit (`requirements.txt`; torch only for retraining). 30-min recording: 1.5 s
(round 8); 2.8 s when re-measured on a busier machine at closure. 24-h recording through the library: peak memory
1.59 GB (re-measured at closure: 1.587 GB). The app itself accepts at most 30 min.

## 20. Reproducibility
- Same input gives the same output (checked every round; `results/r9/closure_checks.json`). Across library versions
  the decisions are identical and shown probabilities differ by less than 10⁻⁷.
- The S2 LightGBM refits to a byte-identical file in a clean environment with lightgbm 4.6.0, and to identical
  predictions with 4.7.0 (`results/r7/verify_refit.json`). The CNN weights are frozen since round 2; CNN retraining is not
  bit-identical across torch versions.
- Tests: `python -m pytest -q`.

## 21. Version and provenance
Round 1 (DS1 model) → round 2 (LightGBM + CNN, 100 patients) → round 3 (context features, decoupled calibration) →
round 4 (no change) → **round 5: S2** (ATR + PDEV) → rounds 6–8 (no candidate passed; S2 unchanged). Earlier models are
archived byte-identical in `models/round1`, `models/round2`, `models/round3`. Selection record: `results/selection_r5.json`.

## 22. Scientific readiness
RhythmCheck has not shown reliable general-purpose N/S/V classification on unseen patients. V detection is supported
by several independent sets at reference positions, but intervals are wide on small sets and end-to-end false V rates
are high. AF false S and sustained S are unresolved. It is an engineered research prototype. It is not ready for
clinical use, and nothing in this project is evidence of clinical safety or benefit.

## Data handling
Uploads are processed in memory for the session and not stored by the app; the host may keep request logs.
