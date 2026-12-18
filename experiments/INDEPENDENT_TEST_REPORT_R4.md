# Round 4 — Independent Test, Verification and Readiness Report

## 1. What was tested
- **Model:** the round-4 model is the round-3 model B4, byte-identical. No round-4 candidate passed the
  frozen rule; see `research/RESEARCH_REPORT_R4.md`. SHA-256 prefixes:
  - lgbm.txt accec96f
  - cnn.npz 64e403ab
  - af_lgbm.txt 58fa5ecf
  - predictor.json c1295f1c
- **Benchmark:** L4, VitalDB Arrhythmia 1.0.0 with VitalDB 1.0.0 lead II at 500 Hz. 482 cases / 473
  subjects. Reserved and manifested before development (commits c74d190, bb8f176).
- **Labels:** harmonised to AAMI (amendment A-L4MAP: beats typed S inside AFIB/AFL become N).
  - Beats: N 596,715; S 26,941; V 16,234; Q 18,972; no F.
  - 162,775 beats lie in AF/AFL.
- **Comparators:** round 2 (`models/round2`), B2r (linear RR + morphology, fit on the 100 dev
  patients), B0 (all N).
- **Not used:** none of the L4 data was used for development, threshold or calibration choices.

## 2. Run history: the first run was invalid
| Run | Commit | Outcome |
|---|---|---|
| 1 | 8fb4345 | **Invalid.** Detector Se 0.41 against the reference beats; ≥ 0.99 on every other database. The annotation clock counts from the start of the `.vital` file, but the loader read the ECG track (which starts 0.2–2,841 s later) from its own start. Features were cut at the wrong positions. Numbers kept in `results/final_r4_l4_INVALID_timebase.json`: S 0.22, V 0.52, AF false-S 0.12, capture 0.89, dECE 0.125 |
| fix 1 | b15c71f | Wrong sign and origin. The label-free validity check failed (Se 0.407). No model was run |
| fix 2 | e87a0dd, d2050ec | Shift = −(first ECG record − file start). Validity check (pre-declared, label-free): detector Se **0.993**, which passes. +P 0.866 is understated, because the ±60 s margins and Noise segments contain beats with no annotation |
| 2 (final) | d2050ec | Reported below. This is the single valid L4 run |

The diagnosis and both fixes used only beat times and file metadata, never class labels or model output.
The model was fixed throughout, so nothing was selected on L4.

## 3. L4 results (run 2, reference beats; 95 % CI resamples subjects)
| | Round 4 (= round 3 B4) | Round 2 | B2r | Target |
|---|---|---|---|---|
| S recall, outside AF | **47.9 %** [35.9, 61.5] | 48.0 % [36.1, 61.5] | 47.9 % [36.7, 60.8] | ≥ 75.9 % — **missed** |
| S precision, outside AF | 58.1 % [50.2, 65.3] | 58.3 % | 41.8 % | — |
| V recall | **91.2 %** [87.3, 95.0] | 89.9 % [85.8, 94.8] | 65.1 % | ≥ 77.7 % — **met** |
| V precision | 67.0 % | 66.5 % | 53.5 % | — |
| macro-F1 (N,S,V), outside AF | 77.6 % [73.8, 81.3] | — | — | — |
| N beats in AF called S | **36.6 %** | 35.9 % | 30.4 % | ≤ 20 % — **missed** |
| Review flag: caught S+V / sent to review | 75.5 % / 22.8 % | 75.9 % / 23.8 % | 82.0 % / 26.1 % | capture ≥ 90 % — **missed** |
| caught: S / V | 61.1 % / 99.3 % | 62.0 % / 98.9 % | 71.9 % / 98.8 % | — |
| Decided-class calibration error (dECE) | 0.066 (AF: 0.151) | 0.059 (AF: 0.197) | 0.078 | ≤ 0.05 — **missed** |
| Top-label ECE / Brier / log loss | 0.032 / 0.149 / 0.43 | 0.059 / 0.276 / 0.67 | 0.078 / 0.357 / 0.96 | — |
| Subjects (≥ 10 V) with V recall < 0.5 | 6 of 162 | 6 of 162 | 67 of 162 | — |

**Secondary, labels as published** (VitalDB's S includes AF-conducted beats), round 4:
- S recall 38.3 %, S precision 87.1 %.
- The high precision comes from AF beats that VitalDB calls S and the model also calls S.

**End-to-end, with the app's own detector** (round 4):
- S recall 48.4 %, S precision 33.7 %; V recall 80.9 %, V precision 31.2 %.
- Extra detections called V: 22,095. Some of them are real but unannotated beats in the margins and Noise
  segments, so e2e precision is a lower bound.

**Beats outside bad-signal-quality segments:**
- S 47.9 % / 59.8 %, V 91.5 % / 81.2 %.
- V precision on clean signal is much higher, so noise drives the false V.

## 4. Interpretation
- **V detection generalises** to a new setting (intraoperative, Korea, a different device). V recall is
  91 % with a narrow CI, comparable to the European ST-T run (93 %) and better than ltafdb (72 %). The
  round-2 → round-3 change made no measurable difference here.
- **S detection does not generalise to this setting.** S recall outside AF is 48 %, and the RR +
  morphology linear baseline gets the same.
  - Most L4 S beats outside AF sit in rhythms where prematurity is weak or absent: sinus-node
    dysfunction, wandering pacemaker / multifocal atrial rhythm, patterned atrial ectopy. MIT-BIH-style
    "premature + normal QRS" detection is not designed for these.
  - Part of the gap is labelling convention; see the limits in section 6.
- **The AF false-S failure is confirmed on a fourth dataset, and it is worse here** (36.6 %).
  - Development NH predicted 0.28–0.31. CORE's 0.20 understated it.
  - The round-4 lead that would address it (AF2, ambulatory AF training data: NH AF false-S
    0.28 → 0.18) was rejected for an S-recall cost on svdb. It was not deployed.
- **Calibration.** Top-label ECE 0.032 is good. Decided-class ECE (0.066) and AF-segment ECE (0.15)
  miss the target.

## 5. Verification
| Check | Result |
|---|---|
| Unit and integration tests | 53 passed (49 earlier tests + 4 new round-4 tests: L4 label harmonisation, NaN filling, canonical fiducial, feature blocks) |
| Clean training environment | Fresh clone of 42e2140 rebuilt from raw WFDB in a new venv (lightgbm 4.7, numpy 2.5.5): refit LightGBM identical to the shipped one (max \|Δp\| 0.0, argmax 1.0 on 235,603 beats) |
| Clean serving environment | Fresh clone of 8fb4345, serving venv without torch: 25 serving tests passed, 1 skipped. Predictions on record 208 are bit-identical to the development environment (hash 04d32e78…) |
| Deployed = evaluated | `models/` is unchanged since round 3, so the evaluated artifact is the one the app ships. The SHA-256 values are listed in section 1 |
| Experiment framework | Reproduces the round-3 OOF exactly (max \|Δ\| 0.0) and the round-3 within-208 F check (0.927/0.911/0.886) |
| Locked-data hygiene | L4 was untouched until run 1, and only aggregates were printed during the manifest builds. Amendments A-L4MAP and A-L4TIME are committed before the runs they affect |

## 6. Limits of this evaluation
- **Label convention:** VitalDB S vs AAMI S. The harmonisation covers AF only. S inside SND, WAP/MAT and
  AVB rhythms is kept as S, but MIT-BIH annotators might call some of these N. The S recall target
  assumes the AAMI definition.
- **Selection bias:** candidate segments were pre-screened by a model trained partly on MIT-BIH.
- **Coverage:** annotation is partial (segments, not whole recordings). There is no F class.
- **Lead and setting:** lead II only, intraoperative. This is a deliberate domain shift.
- **Reuse:** L4 is consumed and must not be used for development.

## 7. Scientific readiness
- **Not ready. The project is scientifically incomplete.**
  - Of five pre-declared L4 targets, one is met (V recall). Missed: S recall, AF false S, review capture
    and calibration.
  - Round 4 did not produce a better model. It produced a better understanding of why the pipeline
    fails: the fiducial mismatch, noise-driven extra detections, AF-as-prematurity, and training-data
    coverage of AF.
- **The defensible claim:** a research demo with good V detection across four independent datasets and
  unreliable S detection outside MIT-BIH-like data. In AF it raises false S calls on 30–37 % of beats.
  It must not be used clinically.
