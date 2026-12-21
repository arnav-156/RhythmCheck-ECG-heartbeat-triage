# RhythmCheck — ECG heartbeat triage (research demo)

> ⚠️ **Research demo, not a diagnostic tool.** Not clinically validated, not a medical device, no
> regulatory clearance. Do not use for diagnosis or treatment decisions.

**Live demo:** _not deployed yet — see [Deploy](#deploy-free)._ Free hosts sleep when idle; the first visit after a pause can take ~30–60 s to wake.

Upload a single-lead ECG (CSV or WFDB) or pick a demo record. RhythmCheck detects every
heartbeat, classifies it into the five AAMI classes (**N** normal, **S** supraventricular ectopic,
**V** ventricular ectopic, **F** fusion, **Q** other), highlights abnormal beats on the waveform,
shows a calibrated confidence for each beat, raises a **needs human review** flag, and warns about
noise, flat lead, impulse spikes and irregular (AF-like) rhythm.

## Project status: closed (2026-12-21)
Eight research rounds and a final audit (round 9) are complete. **The research programme is closed.**
- **Deployed model:** S2 (round 5), unchanged since commit `5b28f2a`. No candidate in rounds 6–8 replaced it.
  Identity check: `python -m scripts.verify_closure_r9`.
- **Verdict:** RhythmCheck has **not** shown reliable general-purpose N/S/V classification on unseen patients.
  - V recall is high on several new populations, but patient intervals are wide on small sets.
  - False V calls are frequent in noise, in short hand-held recordings and after an electrode comes off.
  - About a quarter of beats inside atrial fibrillation are called S, and most beats near an AF start or end.
- **It is** an engineered, reproducible beat-triage research prototype with documented external tests.
- **Full record:** [final closure report](research/FINAL_PROJECT_CLOSURE_REPORT.md) ·
  [research ledger, rounds 1–8](project_memory/RESEARCH_LEDGER_R1_R8.md) ·
  [benchmark registry](project_memory/BENCHMARK_REGISTRY.md) · [model card](MODEL_CARD.md) ·
  [old per-round README text](research/README_ROUND_HISTORY.md).

## Main evidence: tests on people never used for any choice
Each row is one run of a frozen model. Intervals are 95 %, resampling patients unless noted.
"Reference positions" scores the classifier on the annotated beats; "end to end" uses the app's own beat detector.

| Round | Set (people) | Model | What was measured | Result |
|---|---|---|---|---|
| 2 | INCART (32) | round 2 | S / V recall, reference positions | 95.2 % / 89.3 %, S precision 27.7 % |
| 2 | MIT-BIH DS2 (22; inspected before) | round 2 | S / V recall, reference positions | **23.4 %** / 95.7 % |
| 3 | European ST-T (79, unseen leads) | round 3 | S / V recall, reference positions | 80.0 % (70.9–92.1) / 93.0 % (85.3–97.4); S precision 8.7 % |
| 3 | Long-Term AF (84 records) | round 3 | V recall; AF beats called S | 72.2 %; 30.3 % |
| 4 | VitalDB Arrhythmia (473) | round 3 | S outside AF / V recall | **47.9 %** (35.9–61.5) / 91.2 % (87.3–95.0); AF beats called S 36.6 % |
| 5 | SHDB-AF (93) | S2 | AF beats called S | 24.7 % (no interval computed, disclosed) |
| 6 | Icentia11k (800) | S2 | S outside AF / V recall | 85.0 % (75.3–92.6) / 80.7 % (73.8–86.6); AF beats called S 25.6 % (22.4–28.6) |
| 6 | Icentia11k, end to end | S2 | false V calls per hour (pre-declared definition) | 480 against 21 true V; split afterwards: 257 on extra detections, 176 on Q-labelled stretches, 48 on real N/S beats |
| 6 | CPSC 2021 (105) | S2 | AF beats called S | 29.5 % (26.2–32.7) |
| 7 | CPSC 2020 (10) | S2 | V recall, end to end | 91.5 % (**58.3**–97.2) |
| 7 | IRIDIA-AF (50 with AF) | S2 | AF beats called S; within 10 beats of an AF boundary | 25.5 % (21.9–29.5); **63.3 %** (58.4–68.1) |
| 7 | nsrdb (18 healthy) | S2 | V calls per hour: labelled time / all recorded time | 5.4 / 65.6 (electrode-off time) |
| 8 | Long-Term ST (69) | S2 | V / S recall, end to end | 88.0 % (82.7–94.0) / 90.4 % (80.6–96.3); V precision 30.3 % |
| 8 | CinC 2017 (8,528 recordings) | S2 | V calls per hour in recordings labelled normal | 345 (328–363), recordings resampled |

Targets fixed in round 1: S recall ≥ 75.9 %, V recall ≥ 77.7 %, review capture ≥ 90 %; later rounds added AF beats called S ≤ 20 %.
Details, denominators and caveats: [closure report](research/FINAL_PROJECT_CLOSURE_REPORT.md), section 7.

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

## How it works (short)
```
ECG (any fs) → resample 360 Hz → 0.5–40 Hz band-pass → QRS detector (Pan-Tompkins-style)
  → per-beat features (RR, shape, record-relative, rhythm context, RR-only p(AF), atrial-organisation and P-region blocks)
  → LightGBM + small 1-D CNN (averaged) → class decision → shown confidence (vector scaling) → review flag (class ≠ N or confidence < τ = 0.95)
```
Trained on 100 development patients (MIT-BIH DS1 + svdb); the AF rhythm model on afdb. Full description: [MODEL_CARD.md](MODEL_CARD.md).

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


Check that the served model and its outputs are the frozen ones (needs no dataset; DS1 check runs if `data/mitdb` exists):
```bash
python -m scripts.verify_closure_r9
```

## What failed (all rounds)
1. **Sustained or non-premature S beats.** From RR alone they look like sinus rhythm; P-wave, context, GRU and
   episode features did not recover them (development high-S recall about 0.34). MIT-BIH DS2 S recall stayed at 23 %.
2. **S calls inside atrial fibrillation.** 25–37 % of AF beats are called S on six external sets (round-3 model or S2); worst near AF
   starts and ends (63 %). Reweighting, AF context and conditional calibration did not pass the selection rules.
3. **False V calls from noise and extra detections.** Hundreds per hour on long ambulatory and short hand-held
   recordings. Event filters cut them by 13–16 % on development data; the rule required 20 %.
4. **Removed electrode.** The detector finds "beats" in residual signal and S2 often calls them V; dead signal
   also lowers V recall in the readable rest of the recording. Three validity gates (round 8) were rejected.
5. **Fusion (F) beats:** recall about 17–43 %; not learnable from the development data.
6. Each round's failed candidates and the reasons are listed in the [research ledger](project_memory/RESEARCH_LEDGER_R1_R8.md).

## Limitations
See the **Limitations / model card** tab in the app ([MODEL_CARD.md](MODEL_CARD.md)). In short: research use only;
not for children, paced rhythms or 12-lead interpretation; do not rely on classes where the trace is flat, noisy or
shows no heartbeats.

## Repository map
| Path | What |
|---|---|
| `app.py` | Streamlit web app (analyze, results, model card) |
| `rhythmcheck/` | library: `data`, `dsp` (filter, detector, signal quality), `features`, `model`, `pipeline`, `io`, `metrics`, `events`, `validity` (round-8 research gate, not used by the app) |
| `models/` | deployed S2 (round 5); `models/round1/`, `round2/`, `round3/` earlier models, byte-identical archives |
| `scripts/` | downloads, caches, experiments, final evaluations of every round, checks (`verify_closure_r9.py`) |
| `benchmarks/` | reservations, checksums, manifests and validity checks of every external set |
| `results/` | development and benchmark outputs per round (`r6/`, `r7/`, `r8/`, `r9/`); per-beat predictions are git-ignored |
| `research/`, `experiments/`, `verification/`, `planning/`, `project_memory/` | reports, protocols, ledgers, audits and decision records of all rounds |
| `demo/` | 60 s excerpts of DS2 records with reference labels |
| `tests/` | unit, end-to-end, app and protocol tests (`pytest`) |

## Data and licences
- No dataset is redistributed here; the download scripts in `scripts/` (`download_data.py`, `benchmark_r3`–`r7`, `download_r7`/`r8`) fetch them. Development: MIT-BIH Arrhythmia, Supraventricular
  Arrhythmia, AF and Noise Stress Test DBs, Noise Holter DB, MIT-BIH Long-Term ECG DB.
- External test sets: INCART, European ST-T, Long-Term AF, VitalDB Arrhythmia (CC BY 4.0), SHDB-AF, Icentia11k
  (CC BY-NC-SA 4.0, research use), CPSC 2021, CPSC 2020 (licence not stated by the source), IRIDIA-AF (CC BY 4.0),
  MIT-BIH Normal Sinus Rhythm, Long-Term ST, PhysioNet/CinC Challenge 2017; MGH/MF and BUT QDB reserved but not run.
  PhysioNet sets are mostly ODC-By 1.0; each set's licence and version are in [the benchmark registry](project_memory/BENCHMARK_REGISTRY.md).
- The repo contains 60-s demo excerpts of 6 MIT-BIH records (ODC-By, with attribution) and trained model weights.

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
