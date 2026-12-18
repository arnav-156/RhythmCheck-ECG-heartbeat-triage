# Round 5 Protocol — frozen 2026-12-18, before any round-5 experiment

## Data roles
| Role | Data | Use |
|---|---|---|
| Development, score | CORE = MIT-BIH DS1 (22) + svdb (78), GroupKFold(5, shuffle), seeds 0–2 (round-2/3/4 folds) | all CV metrics |
| Development, external strata | NH (Noise Holter DB, Clean+N1, `A` excluded per A-NH), LONG (ltdb, 7 records), AFDB (afdb, 23 records with AFIB intervals; beats from `.qrs`; reported only, because the AF model was fit on afdb) | AF false-S, V, e2e, noise |
| Consumed, never used | DS2, INCART, edb, ltafdb, VitalDB Arrhythmia (L4) | — |
| **Locked L5-B** | MGH/MF Waveform DB 1.0.0, all records with `.ari` | final run only |
| **Locked L5-AF** | SHDB-AF 1.0.1, all records with `.atr` (rhythm-annotated) | final run only |

## L5 definition (fixed now)
- **Reservation:** `benchmarks/r5_reservation.json` (records, subjects, checksums), committed before
  any label is read.
- **L5-B labels:** pre-registered WFDB → AAMI mapping, identical to all training data: N,L,R,e,j → N;
  A,a,J,S → S; V,E → V; F → F; /,f,Q → Q. Other symbols are excluded and counted.
  - The label vocabulary may be audited once, after reservation and before any model run.
  - If a non-standard convention is found (round-4 A-L4MAP precedent), a logged amendment may fix the
    mapping, using label semantics only, never model output.
- **L5-B lead:** the app rule (MLII, else II, else channel 0), with MGH names normalised.
  **Unit:** one record = one upload = one subject.
- **L5-B eligibility:**
  - S ≥ 500 beats from ≥ 15 subjects;
  - V ≥ 1000 beats from ≥ 20 subjects.
  - An ineligible class is reported as "not measurable". It is never replaced by another dataset.
- **L5-AF:**
  - beats = `.qrs` R peaks;
  - rhythm = last "(XXX" mark in `.atr`;
  - AF = (AFIB or (AFL;
  - first channel (CC5).
  - Metrics: **AF false-S** = fraction of beats in AF intervals called S (AAMI: AF-conducted beats are
    N); V-call rate in AF (descriptive); p_af beat-level AUC for AF vs non-AF; recording-level AF
    detection (p_af > 0.7 in > 50 % of beats vs any AF interval).
  - Eligibility: AF in ≥ 20 subjects with ≥ 100 beats.
- **Validity gate (round-4 lesson), label-free, before any model run:** app-detector Se ≥ 0.99 against
  the reference beat times on each component.
  - On failure: diagnose with timing and metadata only, log an amendment, re-check.
  - If still failing: that component is reported as unusable.
- **Subject bootstrap:** 2000 resamples for the CIs.

## Baseline B4 = round-3 deployed model (unchanged in round 4)
Development values (`results/cv_r4.json` B4_lgbm; `results/e0_B4.json`):
- score 0.7632;
- S recall/ppv: DS1 0.647/0.359, svdb 0.684/0.514;
- V recall/ppv: DS1 0.929/0.672, svdb 0.887/0.776;
- high-S S recall 0.348;
- CORE AF false-S 0.198, NH AF false-S 0.283;
- NH V recall ref/e2e 0.693/0.703, LONG V recall ref/e2e 0.888/0.820;
- F within-208 0.908;
- decision-ECE 0.007, NH 0.059;
- patients with V recall < 0.5: 6.

## Pre-registered experiments (one change each; hypotheses fixed now)
| ID | Failure mechanism (from round 4) | Hypothesis | Change | Primary evidence and acceptance |
|---|---|---|---|---|
| A0 (analysis) | AF2 cost svdb S recall (−0.029) | NH strips not in AF contain premature, normal-QRS beats labelled N (unannotated or mislabelled atrial ectopy; `A` unreliable). Training on them teaches "premature + normal QRS = N" | none; compare prematurity × template-similarity of NH-N beats in AF vs non-AF strips, and the S beats AF2 flipped to N | Analysis. It decides whether AF3 is justified |
| AF3 | AF read as prematurity | Beats from **AF strips only** teach "irregular-in-AF = N" without teaching "isolated premature = N" | AF2 with NH training beats restricted to "A. Fib." strips (N and V, Clean+N1); NH subject-grouped CV as AF2 | Rule 2, and ≥ 50 % of AF2's NH AF false-S reduction kept with C2 met |
| AF3b (follow-up, only if AF3 fails C2 alone) | same | Too many NH beats crowd out CORE S | AF3 with NH sample weight scaled so total NH weight = 25 % of CORE N weight | Rule 2 |
| P3 | Train/serve fiducial mismatch | Training on the **detector's own fiducial** (train where you serve) removes the mismatch without the envelope-maximum definition that cost P2 its V precision | CORE reference beats matched by `dsp.detect_beats` (≤ 150 ms) take the detector position for window, features and context. Unmatched reference beats keep the refined position. LightGBM + C2-architecture CNN retrained | **Rule 7** (new, pipeline-fiducial): mean e2e V recall over NH Clean+N1 and LONG ≥ B + 0.02 with e2e V ppv ≥ B − 0.02 on both |
| N3 | Noise extras called V | The classifier has never seen noise detections; Q is tiny in CORE | Add NH N1/N2 **unmatched detections** (extras) as class Q training examples, NH subject-grouped CV | **Rule 5**: e2e V ppv (NH Clean+N1+N2 pooled) ≥ B + 0.02 with C7 met (e2e V recall ≥ B − 0.02); capture ≥ 0.90 |
| S2 | Non-premature S invisible | An ectopic atrial focus changes P morphology against the record's **dominant sinus P template**; gated by atrial organisation so AF (no organised P) does not trigger it | Block PDEV: P-region (−250…−60 ms) correlation and residual vs the template of beats with pre_local in [0.95, 1.05], plus ATR block | Rule 4 (high-S S recall +0.05) or rule 1 |
| C | Combination | Only if ≥ 2 single changes are accepted | union of accepted changes | must be accepted against B and against each accepted parent |

Each candidate gets its own display calibration: vector scaling refit on its own OOF, so decisions are
unchanged by calibration.

## Frozen selection rule (round 5)
**Constraints** (vs B; mean over seeds; all must hold):
- **C1:** V recall ≥ B − 0.01 on DS1, svdb, LONG (ref); V ppv ≥ B − 0.03 on DS1, svdb.
- **C2:** S recall and S ppv ≥ B − 0.02 on DS1 and svdb.
- **C3:** F recall pooled ≥ B − 0.02; within-208 F ≥ 0.85.
- **C4:** decision-ECE ≤ 0.03 overall and ≤ 0.05 on DS1 and svdb; class-wise ECE ≤ B + 0.01.
- **C5:** NH AF false-S ≤ B + 0.01; CORE AF false-S ≤ B + 0.02.
- **C6:** NumPy-only serving; 30-min record ≤ 10 s; 24-h peak RAM ≤ 2 GB.
- **C7:** end-to-end (NH Clean+N1, LONG): S ppv and V recall ≥ B − 0.02; detector unchanged.
- **C8:** dev patients (≥ 10 V) with V recall < 0.5 ≤ B + 1.

**Score:** mean macro-F1(N,S,V) of DS1 and svdb.

**A candidate is accepted** if it meets all constraints and any of:
1. score ≥ B + 0.005 and better in every seed;
2. NH AF false-S ≤ B − 0.03 with score ≥ B − 0.005;
3. mean V recall (DS1, svdb, LONG) ≥ B + 0.02 with score ≥ B − 0.005;
4. high-S S recall ≥ B + 0.05 with score ≥ B − 0.005;
5. e2e V ppv (NH all strata) ≥ B + 0.02 with capture ≥ 0.90 and workload ≤ B + 0.03;
6. calibration-only: decision- or class-wise ECE −0.003 overall and on NH AF;
7. fiducial: mean e2e V recall (NH Clean+N1, LONG) ≥ B + 0.02, e2e V ppv ≥ B − 0.02 on both, score
   ≥ B − 0.005.

**Final pick:**
- the accepted candidate with the most acceptance options met;
- ties in order: lower NH AF false-S, higher e2e V recall, higher score, lower serving cost.
- If nothing is accepted, **the round-3 model stays**.
- A Pareto table is reported for every candidate.

**Stopping:**
- two consecutive rejections per track, at most one follow-up per track;
- the round ends when every planned experiment has run or been ruled out by A0 evidence.

## Final run (once)
Run after the pick is committed and the validity gate has passed. Models: pick (if new), round 3,
round 2, B2r, B0.

**Pre-declared L5 targets:**
- L5-B S recall ≥ 75.9 % (if eligible);
- V recall ≥ 77.7 %;
- review capture ≥ 90 %;
- decision-ECE ≤ 0.05;
- L5-AF AF false-S ≤ 0.20.

Everything is reported as produced. L5 is consumed afterwards.

## Reproducibility
- Seeds 0–2.
- `results/cv_r5.json`; OOF arrays in `results/oof_r5/` (git-ignored).
- Scripts: `scripts/experiments_r5.py`, `scripts/benchmark_r5.py`, `scripts/final_eval_r5.py`.

## Disclosures logged during the round (no rule change)
- **D-AF3b (2026-12-18, after AF3's result and before AF3b's):** AF3b's frozen parameter ("total NH weight =
  25 % of CORE N weight") was written assuming AF2's NH volume. AF3 has only 16 778 NH rows, carrying
  12.4 % of CORE N weight (inverse-frequency class weights). The frozen value therefore **doubles** NH
  weight (×2.0) instead of reducing it, contrary to AF3b's stated hypothesis.
  - AF3b is run exactly as frozen and reported as testing "more NH weight".
  - No corrected down-weighted variant is run: it would be a post-hoc choice made after seeing AF3, and
    a second follow-up in the AF track.
- **A-L5LEN (2026-12-18, after the decision commit 5b28f2a, before any model run on L5): format only.**
  - The headers of mgh061 and mgh127 give signal length 0, and wfdb refuses to read them.
  - The length is inferred from the format-212 file size (1.5 bytes per sample per channel; 1 622 160 and
    1 240 487 samples). Header and .dat are copied with the corrected length to `data/cache/l5/hdrfix/`.
  - No label and no model output was involved.
- **Vocabulary audit (the pre-registered one-time audit, 2026-12-18): no label amendment.**
  - **MGH/MF:** standard WFDB symbols. PhysioNet documents the `.ari` codes as standard and warns of "a
    small number of errors".
    - Class counts: N 1 395 403, S 19 754 (158 subjects), V 20 316 (180), F 788, Q 90 362 (mostly `/`
      paced).
    - Excluded non-beat marks: `x` 7 482, `"` 3 817, `NaN` 1 946, `p` 1 032, `=` 763, `D` 421, `~` 123,
      `?` 17, `r` 28, `+` 15, `)` 1, `s` 1. Also `n` 5 (not in the frozen map; left excluded).
    - Both S and V are eligible.
    - MGH has no rhythm intervals (15 `+` marks), so beats cannot be split by AF on L5-B. Its S is scored
      on every beat.
  - **SHDB-AF:**
    - Rhythm vocabulary: AFIB 794, N 910, AFL 45, AT 57, NOD 8, AB 3, PAT 1 intervals.
    - 10 349 733 R peaks, of which 2 649 464 are in AF/AFL. 70 subjects have ≥ 100 AF beats.
    - AF is eligible.
- **Validity gate result (2026-12-18, label-free, before any model run on L5):**
  - **SHDB-AF passes:** detector Se 0.9992, +P 0.995, no record below 0.9.
  - **MGH/MF fails:** Se 0.978 < 0.99, +P 0.907, 18 records below 0.9.
- **Diagnosis** (timing and metadata only):
  - There is no global timebase or loader error: 232 records align.
  - Misses concentrate in 18 records with record-specific offsets of both signs:
    - mgh055: a tight −156 ms offset with equal beat counts, i.e. per-record annotation alignment or a
      consistent other-wave lock;
    - mgh243: bimodal ±300 ms with 22 % extra detections (T-wave triggering);
    - mgh026: diffuse.
  - Annotations beyond the signal end and flat/NaN segments explain 862 of 34 233 misses.
  - mgh230 and mgh235 have no ECG channel and no reference beats.
- **No amendment is justified.** Re-aligning annotations to the app detector would be circular and
  would flatter the model, and the threshold is not relaxed after seeing the result.
- **Per the frozen rule, L5-B (MGH/MF) is reported as unusable and is not run.** The final run uses
  L5-AF only.
- **Consequence:** round 5 has no new external beat-level (S/V) measurement. The L5-B targets (S and V
  recall, capture, decision-ECE) are "not measured", not "met" or "missed".

## Final-run disclosure (after the L5-AF run)
- **D-CI:** `scripts/final_eval_r5.py` computed point estimates only. It saved no per-record outputs, so
  the pre-declared subject-bootstrap CIs (2000 resamples) were not produced.
  - The benchmark is consumed and was not re-run to add them.
  - The record-median AF false-S is reported as the only spread measure.
- **L5-AF result** (as produced): S2 AF false-S 0.247 (round 3: 0.265). Target ≤ 0.20 **missed**.
