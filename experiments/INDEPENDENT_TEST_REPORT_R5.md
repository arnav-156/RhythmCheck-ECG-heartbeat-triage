# Round 5: independent test, verification and readiness report

## 1. What was tested
- **Model:** the round-5 model, S2 (commit `5b28f2a`).
  - The round-3 LightGBM configuration plus two window blocks computed per upload:
    - ATR: atrial organisation, 3 features;
    - PDEV: P-region deviation from the record's regular-beat P template, 2 features.
  - Paired with the unchanged round-2 C2 CNN and AF rhythm model.
  - τ = 0.95.
  - Accepted by the frozen rule (option 1); see `results/selection_r5.json`.
- **Archive.** The round-3 model is archived byte-identical in `models/round3/`, checked against the
  `f6fdc5a` blobs (`results/verify_r5.json`).
- **Benchmarks** (reserved at `f6fdc5a`, before any label was read):
  - **L5-B MGH/MF (beat-level): failed** the pre-declared label-free validity gate (detector Se 0.978
    < 0.99). Reported **unusable** and **not run**. Diagnosis in `project_memory/ROUND5_PROTOCOL.md`:
    record-specific offsets and T-wave triggering in 18 ICU records; no loader or timebase error;
    re-aligning to our own detector would be circular.
  - **L5-AF SHDB-AF (rhythm-level only): passed** (Se 0.9992, +P 0.995). Run once (section 3).
- **Comparators:** round 3 (`models/round3`), round 2 (`models/round2`), B2r (linear, RR +
  morphology), B0 (all N).

## 2. Verification of the exported model
| Check | Result |
|---|---|
| Selection | Rule applied by code to `results/cv_r5.json`; S2 meets C1–C5, C7, C8; C6 below |
| Serving parity | `train_final_r5.py` asserts on 4 records that served inputs (72 extract() features + one segment's windows) equal the training matrix (< 1e-5), served LightGBM probabilities equal the in-memory model (< 1e-6), and decisions equal argmax |
| Clean-environment reproduction | Fresh clone of `5b28f2a`; new venv (lightgbm 4.7.0, numpy 2.5.5); dataset rebuilt from raw WFDB; refit → max \|Δp\| **0.0**, argmax agreement 1.0 on 235 603 beats; trees identical (7 parameter-footer lines differ in order) |
| C6 latency | 30-min record through `analyze()`: **1.46 s** (limit 10 s) |
| C6 memory | 24-h synthetic record (106 560 beats) in a fresh process: peak working set **1.81 GB** (limit 2 GB), 73 s |
| C6 dependencies | NumPy / SciPy / LightGBM only (blocks use `scipy.ndimage.median_filter`, already a runtime dependency); no torch |
| Corrupted inputs | NaN run, flat line, impulse spikes, 3-s record, DC offset: no crash; probabilities finite and sum to 1. Flat line and short record give 0 beats with warnings |
| Determinism | Two `analyze()` runs identical |
| Backward compatibility | round-2 and round-3 `predictor.json` load unchanged (`blocks` defaults to none) |
| Tests | 56 passed, 1 skipped (the round-3 pick test, which skips because the deployed model is now round 5) |
| Patient separation | Development CV is grouped by record/patient (unchanged folds); NH rows grouped by subject; L5 never used in development |

**Finding.** A 5-s NaN run inside the signal produces no warning: preprocessing fills it and the beats
there are missing. This behaviour predates round 5 and is recorded as a limitation.

## 3. L5-AF results (SHDB-AF, single run)
Source: `results/final_r5_l5.json` (one run, 15 126 s). Numbers copied unedited.

**Data.** 98 records, 93 subjects, 10 349 722 reference beats, of which 2 649 463 lie in AF/AFL intervals.
Detector against reference beats: Se 0.9992, +P 0.9952.

| Model | AF false-S | Record median AF false-S | V-call rate in AF | S-call rate outside AF |
|---|---|---|---|---|
| **round 5 (S2, deployed)** | **0.247** | 0.291 | 0.024 | 0.050 |
| round 3 (B4) | 0.265 | 0.302 | 0.022 | 0.049 |
| round 2 | 0.275 | 0.313 | 0.023 | 0.050 |
| B2r (linear) | 0.275 | 0.310 | 0.012 | 0.052 |

- **End to end** (deployed, app detector, AF beats matched to a detection): AF false-S 0.248.
- **AF rhythm model** (unchanged since round 2): beat-level p_af AUC, AF against non-AF, 0.940.
- **Record-level AF detection** (pre-declared rule: p_af > 0.7 in > 50 % of beats, against "any AF
  interval"): Se 0.234 over 77 records with AF, Sp 1.000 over 21 without.
  - The rule needs AF in most of the record, so it misses records whose AF is only a short part of 24 h.
  - The low Se measures the rule as much as the model.
- **Target.** AF false-S ≤ 0.20: **not met** (0.247).
  - S2 lowers false S in AF by 1.8 points against round 3, the same direction as in development
    (NH 0.283 → 0.261).
  - About one AF beat in four is still called S.
  - V calls in AF rise slightly (0.022 → 0.024).
- **Deviation D-CI.** The protocol pre-declared subject-bootstrap CIs (2000 resamples). The final script
  did not save per-record outputs or compute them, so **no CIs are reported**.
  - The benchmark is consumed; it was not re-run to add them.
  - The record median above is the only spread measure.
- **B0** (all N) is omitted from the table: by construction its AF false-S is 0.

L5-B (MGH/MF): **unusable**, failed the validity gate; no beat-level external result this round.

## 4. Readiness
Pre-declared L5 targets:

| Target | Result |
|---|---|
| L5-B S recall ≥ 75.9 % | not measurable (L5-B unusable) |
| L5-B V recall ≥ 77.7 % | not measurable |
| L5-B review capture ≥ 90 % | not measurable |
| L5-B decision-ECE ≤ 0.05 | not measurable |
| L5-AF AF false-S ≤ 0.20 | **missed** (0.247) |

Measurable targets met: **0 of 1**.

**Engineering readiness: ready for a demo deployment.**
- Serving parity is asserted, and the clean-environment refit is identical.
- Latency and memory are within limits, and the dependencies stay light.
- Corrupted inputs are handled, results are deterministic, and the round-3 model is archived.

**Model readiness: research prototype, not a screening tool.**
- **S beats.** The last validated external beat-level result is still round 4's L4 (VitalDB):
  - S recall outside AF 47.9 %, V 91.2 %;
  - that result is for the round-3 model.
  - Round 5's S gains are development cross-validation only.
- **AF.** About a quarter of AF beats are still called S on an unseen Holter set (SHDB-AF).
- **Noise.** V precision in noisy Holter data remains very low (round-3 baseline: N1 0.026,
  N2 0.004; `project_memory/NOISE_ANALYSIS.md`).
- **Not done.** No clinical validation; not for diagnosis.

**Owner actions (not done by the agent):**
- Streamlit Community Cloud deployment.
- Review and rewrite of the AI-use disclosure.
