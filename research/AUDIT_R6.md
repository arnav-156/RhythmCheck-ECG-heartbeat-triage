# Round 6 audit (Phase 0)

**Date:** 2026-12-19.
**Branch:** `round6`, created from `main` at `165489f` (= origin/main). The working tree was clean.

**Sources read:**
- the round-1 to round-5 reports in `research/`, `experiments/`, `verification/`;
- `project_memory/` (ROUND3/4/5 protocols, EXPERIMENT_LEDGER, DECISION_HISTORY, BENCHMARK_REGISTRY);
- `rhythmcheck/`, `scripts/`, `tests/`, `app.py`, `models/predictor.json`.

## 1. Deployed model and artefact hashes (baseline, before any round-6 change)
| File | SHA-256 |
|---|---|
| models/lgbm.txt (S2) | 016ad3ee2940d1221d1dcdfd3eef60c9e896b1e6da669ca6ae0feb6217637359 |
| models/predictor.json (S2) | dc8d48174ea256777bb4bb80c7719b7712c4e4b1b7ff27e045b528ae37fffd97 |
| models/cnn.npz (round-2 C2) | 64e403aba8a019b011b2a2ba120331fd7141f4bc3dd6316ae2917be287875885 |
| models/af_lgbm.txt | 58fa5ecf13f4c83c6133c2c053c1a5f6f6b523090967903ed22e1de97531c21f |
| models/round3/lgbm.txt (B4) | accec96fbf84bef1bc5ed96cae14af5351e17dd9337a949cffb901d4fd3aab76 |
| models/round3/predictor.json | c1295f1c241210f4a9217b47fd873667567f0f58463658bd6508009bf0012265 |

`predictor.json` (S2) settings:
- `kind=ensemble`, `feature_set=all_rhythm_af`, `use_af`, `ctx`;
- `blocks=[ATR, PDEV]`, `cnn_side=rr_rhythm_af`;
- T 0.783, τ 0.95;
- vector-scaling calibrator in `meta.vector`.

## 2. Architecture and data flow (serving = `rhythmcheck.pipeline.analyze`)
1. **Input.** `io.load_csv` / `io.load_wfdb` call `_validate`:
   - it checks fs, length and flatness;
   - it **silently interpolates NaN gaps** when fewer than 5 % of samples are missing. See §7, defect D1.
2. **Preprocessing.** `dsp.preprocess`: median removal, `nan_to_num`, polyphase resampling to 360 Hz, then a
   0.5–40 Hz zero-phase Butterworth band-pass.
3. **Detection.** `dsp.detect_beats`:
   - Pan–Tompkins style: 5–20 Hz band, |derivative| envelope, adaptive threshold (30 % of P98 in 2-s
     blocks), refractory period and T-wave rejection;
   - then `refine_peaks`: the maximum |deviation| from the local median within ±50 ms.
4. **Beat representation.** `features.extract(sig, r)`:
   - a 252-sample window (−250…+450 ms);
   - 72 engineered features: `RR_NAMES` 9, `MORPH_NAMES` 50 (42 downsampled points + 8 QRS/T/P
     amplitudes), `REC_NAMES` 5 (against the segment's median beat), `rr_irreg`, `RHYTHM_NAMES` 7
     (upper-quantile prematurity, RR spread).
5. **Predictor inputs** (`Predictor.inputs`):
   - the 72 features;
   - `p_af` from `af_lgbm.txt` (RR-only, trained on afdb);
   - `CTXRR_NAMES` 9 (neighbour prematurity / template correlation, run length);
   - window blocks computed over the whole upload:
     - ATR 3: median-filtered beat-to-beat correlation and residual of the detrended P region, 17- and
       65-beat medians;
     - PDEV 2: correlation and residual against the median P region of beats with
       `pre_local` ∈ [0.95, 1.05], or of all beats if there are fewer than 5 of those.
6. **Classifier.**
   - A LightGBM (columns `lgbm_cols`) and a NumPy port of the round-2 C2 CNN (window + side inputs).
   - Decision: argmax of the members' mean (before T).
   - Displayed probabilities: vector scaling. `meta.vector` is used in `predict`.
   - Review flag: the class is not N, or the shown confidence is below τ.
7. **Warnings.** Segment-level: flat line, impulse spikes, irregular rhythm (p_af > 0.7 in > 50 % of beats),
   implausible heart rate, high noise (`noise_index`), many atypical beats called N.
   - The AF gate (`af_gate`) is opt-in and off by default.

**Training (S2, `scripts/train_final_r5.py`).**
- Data: DS1 + svdb (100 development patients), with features computed at reference annotations moved by
  `refine_peaks`. This is the same refinement serving applies to detections.
- The window blocks are computed per record; serving computes them per upload.
- Parity is asserted on 4 records: served inputs equal the training matrix within 1e-5; probabilities
  within 1e-6.

## 3. Training/serving parity: what is and is not the same
- **Same:** the feature code, the refinement step, block computation (per record vs per upload; asserted
  on full records), and the decision rule.
- **Different by design: the fiducial source.**
  - Training uses refined *annotations*; serving uses refined *detections*.
  - Round-5 FID: 43 % of V beats are served more than 20 ms from the training fiducial (p90 139 ms),
    systematically by record.
  - P2 (canonical alignment) and P3 (train at detector positions) both raised e2e V recall and both lost
    V precision. Both were rejected.
- **Different by design: segment length.** Blocks and record-normalised features depend on the upload
  length. Short uploads give noisier templates; this is not quantified per length.

## 4. Dataset inventory (roles)
| Role | Data |
|---|---|
| Development (CV) | CORE = MIT-BIH DS1 (22) + svdb (78); GroupKFold 5, seeds 0–2 |
| Development strata | NH (Noise Holter, Clean / N1 / N2, `A` unreliable); LONG (ltdb, 7); AFDB (AF model) |
| Consumed (not for new testing) | DS2, INCART, edb, ltafdb, VitalDB L4, SHDB-AF L5-AF |
| Unusable | MGH/MF (L5-B: failed detector-validity gate, Se 0.978; never evaluated) |
| Noise source (never labels) | nstdb (bw/em/ma) |

## 5. Historical experiments (do not repeat under a new name)
| Track | Tried | Outcome |
|---|---|---|
| AF / S | A1 (P features), AF1 (ATR alone), AF2 (NH in training), AF3 (NH AF strips), AF3b (weighted), CAL1 (AF-conditional calibration), hard AF gate (R2-5) | AF1 +0.0042, not enough on its own. AF2/AF3/AF3b cut NH AF false-S to 0.18–0.20, but **svdb S recall −0.020 to −0.029** (C2). The gate lost 11 % of real S |
| Sustained S | A2a/b (context), S1 (RR episodes), A3 (GRU), C1 (hierarchical), S2 (PDEV + ATR, accepted), P3 | High-S S recall stayed at 0.32–0.35 for every candidate except P3 (0.411, rejected on V precision) |
| V / noise | P1 (SQI routing to unreadable), N3 (noise extras as Q), V1 (non-premature template) | P1/N3 hide real V. N3: noise V 14 558 → 739, but NH e2e V recall 0.703 → 0.569 |
| Fiducial | P2 (canonical alignment), P3 (detector positions) | e2e V recall +0.02 to +0.024; svdb V ppv −0.09 to −0.10 |
| Calibration | D1–D5, CAL1, CAL2 | D5 accepted (vector scaling). Prior-shift adaptation failed |

## 6. Known failure mechanisms (each backed by a measured dev result or a ≥ 2-dataset external result)
- **F1. Prematurity is the main S cue.** AF-conducted beats are premature-looking, so AF false-S is
  0.25–0.37 externally on 5 datasets (S2 0.247 on SHDB-AF).
- **F2. Sustained or non-premature S has no prematurity cue.** The PDEV template (regular-RR beats) can be
  *built from the ectopic run itself*: during an ectopic atrial rhythm the ectopic beats are the locally
  regular ones. This is a hypothesis grounded in the code (§2.5); it is tested in round 6.
- **F3. Noise.** Noise-triggered detections and noisy N beats get V-like morphology. Round-3 e2e V ppv:
  N1 0.026, N2 0.004. Most noise V calls are *extra detections*, not reference beats (N3 analysis).
- **F4. Fiducial mismatch** between training (refined annotations) and serving (refined detections) for
  V beats.
- **F5. Missing-data policy.** Sub-5 % NaN gaps are interpolated in `io`. In `analyze`, NaN is zero-filled
  after median removal. Beats in a gap get classified with no warning (D1).

## 7. Engineering constraints and defects
**Budgets (kept from round 5):**
- 30-min record ≤ 10 s (S2: 1.46 s);
- 24-h record ≤ 2 GB peak RAM (S2: 1.81 GB, close to the limit);
- serving on NumPy/SciPy/LightGBM only, no torch.

**D1 (open since round 5).** NaN segments are filled and classified with no flag or warning. The fix is
planned in Phase 7 with a regression test, independent of the model.

**D2.** `final_eval_r5.py` did not keep per-record outputs (D-CI). The round-6 final eval must save them
before running.

## 8. Reproducibility status
- **S2 LightGBM:** reproduced bit-identically from a fresh clone and a fresh venv (round 5 R-CE).
- **CNN:** round-2 weights, frozen. Retraining is not bit-identical across torch versions (round 3), so
  round-6 candidates keep the CNN frozen unless a candidate needs otherwise.
- **Tests:** 56 pass, 1 skipped.

## 9. Prioritised research opportunities (input to the literature review and experiment plan)
1. **Track B, uncontaminated sinus reference** for PDEV (F2).
   - Cheap: a feature-only change, same infrastructure as S2.
   - Directly testable on the high-S subgroup.
2. **Track A, AF vs ectopy without reweighting.**
   - The AF3 family failed because NH AF rows *teach "irregular ⇒ N"*, which also hits svdb's frequent,
     irregular S.
   - A local, beat-relative prematurity measure scaled by the surrounding RR dispersion is an untested
     cue. In AF the short RR is typical of the neighbourhood; in sinus with PACs it is an outlier.
3. **Track D, fiducial tolerance** by training on both annotation and detector positions.
   - Untested: P2 replaced the fiducial and P3 replaced the training positions.
   - Both matrices already exist: the standard CORE build and the `core_detfid` cache.
4. **Track C, noise-robust V.**
   - Training-time noise augmentation of CORE windows with nstdb noise keeps labels: V stays V, N stays N.
     It never teaches "noise ⇒ Q", unlike N3.
   - It targets noisy *reference* beats, not extra detections, so the expected effect is partial (F3).
5. **Track E (analysis, not a candidate).** A stage-wise error decomposition on NH/LONG, extending
   round 4's E0 with missing-data and calibration stages.
6. **Engineering:** D1 (missing data) and D2 (per-record outputs).
