# Problem Specification

## What must be solved
A public, login-free webpage (phone-usable, loads < 60 s) where a user uploads an ECG segment
(CSV or WFDB) or picks a demo record; the app detects beats, classifies each into AAMI N/S/V/F/Q,
highlights abnormal beats on the waveform, shows a confidence value and a "needs human review"
flag. States clearly it is a research demo, not a diagnostic tool. Contains a Limitations / Model
Card page.

## Why it is difficult
- Inter-patient generalisation with only 22 training patients.
- Extreme imbalance (N ≈ 89 %, F < 1 %, Q ≈ 0 % in DS2).
- S beats are morphologically normal; only timing (prematurity) separates them.
- Uploaded data comes from unknown devices/leads/sampling rates/noise.

## Essential vs desirable
| Essential (brief) | Desirable |
|---|---|
| DS1/DS2 inter-patient split, paced records excluded | Record-bootstrap CIs |
| Per-class precision/recall, confusion matrix | End-to-end (detector) metrics |
| Imbalance handling explained | Ensemble |
| Calibration (ECE, reliability diagram) | Noise robustness (stretch) |
| ≥ 2 baselines + model in one held-out table | |
| CSV + WFDB upload, demo records, highlight, confidence, review flag | |
| Disclaimer, model card page, "What failed" in README | |
| README (3-command run), requirements, data download script, tests, ≥ 8 commits | |

## Out of scope (do not build)
Multi-lead fusion, rhythm-level diagnosis (AF episodes etc.), user accounts, storage of uploads,
LLM explanations, paced-rhythm handling.

## Failure modes to guard against
Patient leakage; tuning on DS2; reporting accuracy instead of minority recall; over-confident
probabilities after class weighting; detector misses breaking the pipeline; crashes on malformed
CSV; wrong sampling-rate assumption on uploads; mis-mapped annotation symbols.
