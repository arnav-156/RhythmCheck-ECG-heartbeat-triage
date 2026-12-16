# RhythmCheck — ECG heartbeat triage (research demo)

> ⚠️ **Research demo, not a diagnostic tool.** Not clinically validated. Do not use for diagnosis
> or treatment decisions.

**Live demo:** _not deployed yet — see [Deploy](#deploy-free)._ Free hosts sleep when idle; the first visit after a pause can take ~30–60 s to wake.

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

| Split (same LightGBM, same features) | patients in both train & test | accuracy | S recall | V recall | F recall |
|---|---|---|---|---|---|
| Random beat split (**wrong**) | 44 | 0.993 | 0.95 | 0.99 | 0.88 |
| Inter-patient DS1 → DS2 (**right**) | 0 | 0.936 | 0.11 | 0.96 | 0.13 |

Same code, same features: S recall drops from 0.95 to 0.11 when the patients are new.
Accuracy barely moves (0.99 → 0.94) — which is why accuracy is the wrong headline number.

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
**Beat detection.** Pan-Tompkins-style detector: 5–20 Hz band, smoothed |derivative| envelope
(not squared — squaring let large PVCs hide neighbouring normal beats), adaptive threshold,
search-back, T-wave/duplicate rejection, signal-peak-level check. DS2: Se 99.91 %, +P 99.02 %.

**Per-beat features (all label-free, computed only from the uploaded segment).**
RR intervals (previous, next, local and long-term medians and their ratios), beat-shape
scalars (QRS width/amplitude, P and T energy), a 42-point downsampled beat, local RR
irregularity, and **record-normalised features**: each beat compared with the segment's own
median beat (correlation, distance, amplitude and width ratios). This is a free, unsupervised
form of patient adaptation and was the single biggest gain in cross-validation.

**Classifier.** Average of two models:
1. **Hybrid 1-D CNN** (33k parameters): 4 conv blocks over a 0.7 s beat window + an MLP branch
   for RR / record-normalised features. Trained with class-weighted cross-entropy and
   augmentation (scaling, offset, shift, noise). Served with a numpy forward pass (no torch).
2. **LightGBM** on scale-free features (RR *ratios*, shape scalars, record-normalised features),
   strongly regularised (7 leaves, ≥ 400 samples per leaf, extra-trees).

**Class imbalance.** N is ~90 % of beats. We use inverse-frequency ("balanced") class weights in
both models; DS1-CV compared none / square-root / balanced weighting: S recall 0.22 / 0.24 / 0.32
(LightGBM). Weighting inflates minority probabilities, so calibration is checked separately.

**Calibration.** Temperature scaling fit on out-of-fold predictions of held-out DS1 patients
(T = 0.99: the ensemble was already calibrated). Reported as top-label ECE + reliability diagram.

**Triage rule.** A beat needs human review if the predicted class is not N **or** the
calibrated confidence is below τ. τ = smallest value giving ≥ 90 % abnormal-beat capture on
DS1 out-of-fold predictions (τ = 0.30; adjustable in the app).

**Model selection.** 23 configurations compared with patient-grouped 5-fold CV on DS1 (3 seeds;
2 for CNNs) under a selection rule frozen before the CNN results came in. Details:
[experiments/ARCHITECTURE_SELECTION_REPORT.md](experiments/ARCHITECTURE_SELECTION_REPORT.md).

## Results on held-out patients (DS2, 22 unseen patients, 49,712 beats)
Trained on DS1 only; every number below was computed once, after model selection.
Recall = sensitivity (Se), precision = positive predictivity (+P), in %.

| Model | S recall | S precision | V recall | V precision | F recall | macro-F1 (N,S,V) | accuracy |
|---|---|---|---|---|---|---|---|
| B0: always 'normal' | 0.0 | – | 0.0 | – | 0.0 | 31.4 | 89.0 |
| B1: logistic regression, RR intervals | 8.5 | 6.7 | 84.6 | 55.8 | 69.6 | 52.6 | 71.4 |
| B2: linear, RR + morphology (de Chazal-style) | 17.4 | 12.8 | 85.5 | 55.1 | 54.4 | 56.2 | 77.1 |
| **RhythmCheck ensemble** | 20.8 | 10.3 | 93.7 | 82.7 | 44.3 | 64.7 | 86.2 |
| RhythmCheck + own beat detector | 20.0 | 9.8 | 94.6 | 84.6 | 40.6 | 64.9 | 86.2 |

- 95 % CI by resampling **patients** (beats within a patient are not independent):
  ensemble S recall 9–87 %, V recall
  86–97 %, macro-F1
  60–69 %. The huge S interval is
  record 232 (75 % of test S beats).
- Published honest-protocol reference: de Chazal 2004 S 75.9 / 38.5, V 77.7 / 81.9.
  **We beat it on V and are far below it on S.**
- **Calibration:** ECE 0.020 on unseen patients (temperature T = 0.99).
- **Triage:** review flag catches 72 % of abnormal beats (V 99.6 %,
  S 28 %) while sending 18 % of beats to review.
- **Beat detector:** Se 99.91 %, +P 99.02 % (150 ms window).

<img src="results/figures/confusion_model.png" width="360"> <img src="results/figures/reliability.png" width="320">

Confusion matrix: most S errors are S→N (record 232); most N errors are N→S in AF patients.

### External test: a different database (no retuning)
MIT-BIH Supraventricular Arrhythmia Database (svdb): 78 other patients, 128 Hz, unspecified lead,
184,582 beats of which 12,198 S — rich in exactly the class that failed on DS2.
Frozen model, same code (`python -m scripts.external_eval`).

| Model | S recall | S precision | V recall | V precision | macro-F1 (N,S,V) | ECE |
|---|---|---|---|---|---|---|
| B1 RR logistic regression | 25.4 | 35.3 | 69.9 | 39.4 | 55.2 | 0.278 |
| B2 linear RR + morphology | 31.2 | 24.0 | 80.0 | 31.0 | 51.6 | 0.071 |
| **RhythmCheck ensemble** | 66.0 | 39.8 | 83.4 | 77.2 | 74.7 | 0.008 |

Review flag on svdb: catches 87.5 % of abnormal beats (S 79 %) at a
19 % review load. Detector Se 99.90 %, +P 99.39 %.
So the DS2 S failure is concentrated in one atypical patient, not a total collapse — but S recall
(66 %) is still below the 75.9 % target.

### Robustness to real noise (stretch goal)
Real baseline-wander and muscle-artefact recordings (MIT-BIH Noise Stress Test DB) added to the
first 10 min of every DS2 record (`python -m scripts.noise_eval`).

| Condition | detector Se | detector +P | V recall | V precision | S recall | review load |
|---|---|---|---|---|---|---|
| clean | 99.9 | 99.4 | 93.1 | 92.6 | 18.3 | 14.9 |
| bw 24dB | 99.9 | 99.4 | 93.2 | 92.5 | 18.3 | 14.9 |
| bw 12dB | 99.9 | 99.4 | 93.1 | 92.8 | 17.9 | 14.9 |
| bw 6dB | 99.9 | 99.4 | 92.9 | 91.4 | 17.3 | 15.0 |
| bw 0dB | 99.9 | 99.4 | 92.6 | 90.8 | 17.9 | 15.3 |
| ma 24dB | 99.9 | 99.4 | 93.0 | 92.0 | 18.1 | 14.7 |
| ma 12dB | 99.9 | 99.0 | 92.3 | 92.0 | 18.1 | 15.1 |
| ma 6dB | 99.8 | 96.2 | 90.0 | 85.5 | 18.5 | 17.3 |
| ma 0dB | 99.8 | 83.9 | 81.1 | 57.0 | 16.4 | 26.9 |

Baseline wander is harmless even at 0 dB (the 0.5 Hz high-pass removes it). Muscle artefact
starts to hurt at 6 dB; at 0 dB the detector invents beats (+P 84 %) and V precision halves.
The app shows a noise warning when the signal-quality index exceeds the clean-data range.

<img src="results/figures/noise.png" width="640">

## How to run (3 commands)
```bash
pip install -r requirements.txt
python scripts/download_data.py      # MIT-BIH + noise records from PhysioNet (~110 MB, only needed to retrain)
streamlit run app.py                 # the trained model and demo records are in the repo
```
Full reproduction (≈ 2 h on a 12-thread CPU, no GPU needed; training needs `pip install torch`):
```bash
python -m scripts.build_dataset                       # beats + features cache
python -m scripts.experiments B0_majority B1_lr_rr B2_lr_rr_morph B_lgbm_invariant_irreg_reg   # DS1 grouped CV, 3 seeds
python -m scripts.experiments C_cnn --seeds 2                       # all configs: scripts/experiments.py CONFIGS
python -m scripts.ensemble_oof "E_cnn+lgbm_inv_irreg_reg=C_cnn+B_lgbm_invariant_irreg_reg"
python -m scripts.train_final --kind ensemble --lgbm-config B_lgbm_invariant_irreg_reg --cnn-config C_cnn
python -m scripts.evaluate && python -m scripts.noise_eval && python -m scripts.trap_demo
python scripts/download_data.py --external && python -m scripts.external_eval   # svdb external test
python -m pytest -q
```

## Deploy (free)
**Streamlit Community Cloud:** sign in at share.streamlit.io with GitHub → *Create app* → this
repo, branch `main`, file `app.py`, Python 3.12 → *Deploy*. Runtime needs only
`requirements.txt` (no torch: the CNN runs in numpy); model and demo files are in the repo.
**Hugging Face Spaces** also works (Streamlit/Docker Space pointing at `app.py`).

## What failed
Honest list, most important first. Evidence in `verification/ADVERSARIAL_REVIEW.md`.

1. **S (supraventricular) recall on new patients is 20.8 % — the main goal was not met**
   (target ≥ 75.9 %, the de Chazal 2004 level). 75 % of the test S beats come from one patient
   (record 232) whose S beats *are* the dominant rhythm; the model found 68 of 1,382. Our S
   detection relies on "premature compared with this patient's own rhythm", which inverts when
   ectopic beats are the rhythm. Training patients never have more than 13 % S beats, so
   cross-validation could not warn us. In the other 21 test patients S recall is 69 %. We did
   **not** retune on the test set to fix this.
2. **False S alarms in atrial fibrillation.** S precision is 10 %; 70 % of false S alarms come
   from five AF/flutter patients. An "RR irregularity" feature built for this helped only within
   noise. A beat-by-beat classifier lacks rhythm context.
3. **Triage target missed**: the review flag catches 72 % of abnormal beats on test patients
   (target 90 %): 99.6 % of V beats but 28 % of S beats. Raising the threshold barely helps
   because the missed S beats are predicted *normal with high confidence*.
4. **Temperature scaling did not transfer across patients for linear models**: fit on some
   patients, it made calibration *worse* on others (ECE 0.077 → 0.120). For the final ensemble
   it was a no-op (T = 0.99).
5. **First QRS detector missed 14 % of beats in record 228** (squared energy: big PVCs raised the
   threshold above normal beats). Fixed; a later fix for false beats inside long pauses was
   prompted by a test-set observation and is labelled as such.
6. **A train/serve bug**: the final-training script ignored the "strong regularisation" flag, so
   the deployed model would have differed from the validated one. Caught in code review.
7. **No warning under heavy noise** in the first app version (40 phantom beats, silent). Fixed
   with a signal-quality index; isolated impulse spikes are still not detected.
8. **The ensemble barely beats LightGBM alone** in cross-validation (inside our tie band); its
   clearest benefit is on V beats.
9. **Fusion (F) and Q beats are not learnable here** (F recall 44 %, precision 12 %; 7 Q test
   beats).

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
Built with **Claude Code (Claude Opus 5.5)** as an AI pair-programmer. Specifically, the assistant:
- searched the literature and drafted `research/` and `planning/` documents;
- wrote the first drafts of all code (`rhythmcheck/`, `scripts/`, `app.py`, tests);
- ran the experiments and proposed fixes for problems it found (detector misses, the
  train/serve flag bug, missing noise warnings);
- drafted this README and the model card.
Decisions that matter for honesty — the DS1/DS2 protocol, freezing the selection rule before
seeing CNN results, not retuning on the test set after the S-recall failure — are recorded in
`planning/DECISION_LOG.md`. All numbers in this README come from scripts in this repository and
can be regenerated.

## Credits
MIT-BIH Arrhythmia Database and MIT-BIH Noise Stress Test Database: Moody GB, Mark RG (PhysioNet,
ODC Attribution License); Goldberger et al., PhysioBank/PhysioNet, Circulation 2000.
Inter-patient split: de Chazal P, O'Dwyer M, Reilly RB, IEEE TBME 51(7), 2004.
