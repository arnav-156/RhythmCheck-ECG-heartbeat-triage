# RhythmCheck — ECG heartbeat triage (research demo)

> ⚠️ **Research demo, not a diagnostic tool.** Not clinically validated. Do not use for diagnosis
> or treatment decisions.

**Live demo:** LIVE_URL_PLACEHOLDER

Upload a single-lead ECG (CSV or WFDB) or pick a demo record. RhythmCheck detects every
heartbeat, classifies it into the five AAMI classes (**N** normal, **S** supraventricular ectopic,
**V** ventricular ectopic, **F** fusion, **Q** other), highlights abnormal beats on the waveform,
shows a calibrated confidence for each beat and raises a **needs human review** flag.

## The problem — and the trap
Doctors and wearables produce far more ECG than people can read; a triage tool should send the
few beats that matter to a human. Data: [MIT-BIH Arrhythmia Database](https://physionet.org/content/mitdb/1.0.0/)
(48 half-hour Holter records, 47 patients, cardiologist beat labels).

**The trap.** Beats of the same patient look alike. If beats are split randomly, the same
patients sit in training and test and the model looks near-perfect. We measured it with the
*same* model and features (`scripts/trap_demo.py`):

TRAP_TABLE_PLACEHOLDER

**How we avoid it.** Inter-patient split of de Chazal et al. (2004): train on 22 patients (DS1),
test on 22 *other* patients (DS2); paced records 102/104/107/217 excluded. Every model choice
(features, classifier, class weights, temperature, review threshold, detector settings) was made
with **patient-grouped 5-fold cross-validation inside DS1**. DS2 was used for reporting. We report
minority-class recall (S, V), not accuracy: predicting "normal" for every beat already gets 89 %
accuracy on DS2.

## Approach
```
ECG (any fs) → resample 360 Hz → 0.5–40 Hz band-pass → QRS detector (Pan-Tompkins-style)
  → per-beat features → classifier → temperature scaling → review flag → waveform highlight
```
APPROACH_PLACEHOLDER

## Results on held-out patients (DS2, 22 unseen patients, 49,712 beats)
RESULTS_PLACEHOLDER

## How to run (3 commands)
```bash
pip install -r requirements.txt
python scripts/download_data.py      # MIT-BIH + noise records from PhysioNet (~110 MB, only needed to retrain)
streamlit run app.py                 # the trained model and demo records are in the repo
```
Full reproduction (≈ 1.5 h on a 12-thread CPU, no GPU needed):
```bash
python -m scripts.build_dataset                       # beats + features cache
python -m scripts.experiments B0_majority B1_lr_rr B2_lr_rr_morph ...   # DS1 grouped CV (see CONFIGS)
python -m scripts.train_final --kind lgbm --lgbm-config FINAL_CONFIG
python -m scripts.evaluate && python -m scripts.noise_eval && python -m scripts.trap_demo
python -m pytest -q
```

## What failed
WHAT_FAILED_PLACEHOLDER

## Limitations
See the **Limitations / model card** tab in the app ([MODEL_CARD.md](MODEL_CARD.md)).

## Repository map
| Path | What |
|---|---|
| `app.py` | Streamlit web app (analyze, results, model card) |
| `rhythmcheck/` | library: `data` (splits, AAMI map), `dsp` (filter, detector), `features`, `model`, `pipeline`, `io` (validated parsing), `metrics` |
| `scripts/` | download, dataset build, experiments, final training, evaluation, noise test, trap demo |
| `models/` | deployed model (LightGBM text model + temperature + threshold) |
| `demo/` | 60 s excerpts of DS2 records (unseen patients) with reference labels |
| `results/` | CV table, OOF predictions, DS2 evaluation, figures |
| `research/`, `planning/`, `experiments/`, `verification/`, `project_memory/` | research report, plan, experiment and verification records |
| `tests/` | unit + end-to-end tests (`pytest`) |

## AI-use disclosure
AI_PLACEHOLDER

## Credits
MIT-BIH Arrhythmia Database and MIT-BIH Noise Stress Test Database: Moody GB, Mark RG (PhysioNet,
ODC Attribution License); Goldberger et al., PhysioBank/PhysioNet, Circulation 2000.
Inter-patient split: de Chazal P, O'Dwyer M, Reilly RB, IEEE TBME 51(7), 2004.
