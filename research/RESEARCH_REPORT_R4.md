# RhythmCheck — Round 4 Research Report

Pipeline reliability and generalization. Every development number below comes from development data only.
The locked benchmark L4 (VitalDB Arrhythmia) was touched only by the final evaluation; see "L4 results".

## 1. Summary
- **No round-4 candidate passed the frozen selection rule.** The deployed model is still the round-3 model
  B4, with byte-identical files.
  - Eight experiments ran: AF1, AF2, P1, P2, V1, S1, CAL1 and CAL2.
  - The rule's constraints were not relaxed after results were seen.
  - Each research track reached its stopping rule, so this is a plateau.
- **The main reliability findings are about the pipeline, not the classifier.**
  - **Train/serve fiducial mismatch.** 43 % of V beats are served at a fiducial more than 20 ms from the
    one the classifier was trained on. This halves end-to-end V recall in some long recordings.
  - **Noise.** Extra detections in noisy strips cause most false V calls.
  - **AF false S.** A large development AF stratum (Noise Holter DB) reproduces the external AF false-S
    failure (0.28 vs ltafdb 0.30). The round-3 development set understated it (0.20).
- **Clean-environment training gap: closed.** A fresh clone, rebuilt from raw WFDB in a new venv,
  reproduces the shipped LightGBM exactly (max |Δp| 0.0 on 235,603 beats).
- **L4 had two data-handling problems.** Both were found before or at the first run, both are
  disclosed, and both were fixed by logged amendments:
  - **A-L4MAP:** AF-conducted beats are labelled S in VitalDB but N under AAMI.
  - **A-L4TIME:** the annotation clock starts at the ECG track, not at the file start. The first L4 run
    is invalid because of it.

## 2. Benchmark reservation
- Full table: `research/DATASET_RESERVATION_R4.md`.
- Protocol and amendments: `project_memory/ROUND4_PROTOCOL.md`.
- Manifest: `benchmarks/r4_manifest.json` (checksums and aggregates only).
- VitalDB Arrhythmia (482 cases / 473 subjects, 500 Hz lead II, CC BY 4.0) was chosen because:
  - it has expert beat labels (N/S/V/Q, at least 2 of 5 anesthesiologists, κ 0.93);
  - it has 111 AF cases;
  - its setting (intraoperative, Korea) differs from all development data.
- Known limits:
  - candidate segments were pre-screened by a model trained partly on MIT-BIH (selection bias);
  - there is no F class;
  - annotation is partial (segments, not whole recordings);
  - context is short (median 22 min);
  - the labelling convention differs from AAMI (A-L4MAP).

## 3. Pipeline error attribution (E0–E2)
Full report: `project_memory/PIPELINE_ERROR_ANALYSIS.md`.

| Stratum | Detector Se/+P | V recall ref → e2e | AF false-S | decision-ECE |
|---|---|---|---|---|
| NH Clean | 99.5 / 96.0 | 0.68 → 0.70 | 0.31 | 0.054 |
| NH N2 (noisy) | 79.0 / 73.4 | 0.88 → 0.79 (ppv 0.9 %) | 0.05 | 0.206 |
| LONG (ltdb 7 × 14–22 h) | 99.85 / 99.45 | 0.89 → 0.82 | — | 0.022 |
| CORE (dev OOF) | 99.9 / 99.2 | 0.93 / 0.89 | 0.20 | 0.007 |

Error mechanisms, ranked by consequence:
1. fiducial mismatch (e2e V);
2. AF irregularity read as prematurity (false S);
3. noise-induced extra detections called V;
4. V-dense segments contaminating record templates;
5. context changes from missed or extra neighbours.

AF-state estimation is not reliable enough to gate on. p_af has AUC 0.92, but only 11.6 % of beats with
p_af > 0.9 are AF, and 34 % of true S beats have p_af > 0.5.

## 4. Experiments
One change each. Seeds 0–2, patient-grouped 5-fold CV over CORE (DS1 + svdb, the round-2/3 folds), plus
NH and LONG external-to-training strata. Ledger: `project_memory/EXPERIMENT_LEDGER.md`. Raw results:
`results/cv_r4.json`, `results/cal_r4.json`, `results/p1_sqi_r4.json`.

| metric | B4 (baseline) | AF1 atrial org. | AF2 +NH training | P2 canonical fiducial | V1 non-premature template | S1 RR episodes |
|---|---|---|---|---|---|---|
| score (mean macro-F1 DS1, svdb) | 0.7632 | 0.7674 | **0.7712** | 0.7457 | 0.7636 | 0.7605 |
| S recall DS1 / svdb | 0.647 / 0.684 | 0.668 / 0.681 | 0.631 / **0.655** | 0.645 / 0.696 | 0.626 / 0.685 | 0.626 / 0.681 |
| S ppv DS1 / svdb | 0.359 / 0.514 | 0.387 / 0.513 | 0.380 / 0.548 | 0.324 / 0.507 | 0.351 / 0.512 | 0.351 / 0.514 |
| high-S S recall | 0.348 | 0.340 | 0.314 | **0.416** | 0.346 | 0.339 |
| V recall DS1 / svdb | 0.929 / 0.887 | 0.931 / 0.888 | 0.945 / 0.891 | 0.917 / 0.883 | 0.940 / 0.889 | 0.930 / 0.885 |
| V ppv DS1 / svdb | 0.672 / 0.776 | 0.668 / 0.774 | 0.681 / 0.787 | 0.666 / **0.680** | 0.682 / 0.779 | 0.667 / 0.778 |
| F within-208 | 0.908 | 0.919 | — | 0.940 | 0.905 | — |
| CORE AF false-S | 0.198 | 0.178 | 0.182 | 0.218 | 0.201 | 0.204 |
| NH AF false-S | 0.283 | 0.268 | **0.180** | 0.245 | 0.285 | — |
| NH V recall ref / e2e | 0.693 / 0.703 | 0.697 / 0.705 | 0.753 / — | 0.759 / 0.744 | 0.696 / 0.708 | — |
| LONG V recall ref / e2e | 0.888 / 0.820 | 0.891 / 0.825 | — | 0.859 / **0.858** | 0.891 / 0.822 | — |
| decision-ECE CORE / NH | 0.007 / 0.059 | 0.006 / 0.057 | 0.008 / 0.050 | 0.010 / 0.056 | 0.007 / 0.059 | 0.007 / — |
| Decision | baseline | rejected (below +0.005 / −0.03) | rejected (C2: svdb S −0.029) | rejected (C1: svdb V ppv −0.096) | rejected (V +0.006 < +0.02) | rejected |

Not in the table:
- **P1 (signal-quality routing).** Rejected: V recall in N1/N2 strips fell 0.07–0.08 for a negligible ppv
  gain.
- **CAL1 (AF-conditional vector scaling).** Rejected: ECE −0.0004 overall, below the −0.003 the rule
  requires.
- **CAL2 (per-upload Saerens EM).** Rejected, and degenerate: the per-record prior estimate collapses onto
  F or Q. This was verified not to be a code bug. It is the documented failure of EM on posteriors without
  bias-corrected calibration.

**Pareto reading.**
- **AF2 (train with ambulatory AF data)** is the most useful lead. It improved AF false-S, V recall, V
  precision and NH calibration together, but it costs S recall on svdb beyond the frozen tolerance.
- **P2 (canonical fiducial)** confirms the e2e V mechanism, but the envelope-maximum fiducial hurts V
  precision.
- A next round should test the two together with an S-preserving constraint: a different fiducial
  definition, and NH weighting rather than plain pooling.

## 5. L4 results (single valid run; details and the invalid first run in `experiments/INDEPENDENT_TEST_REPORT_R4.md`)
| Model on L4 (473 subjects) | S recall outside AF | V recall | AF false-S | capture / review | dECE |
|---|---|---|---|---|---|
| Round 4 = round 3 (B4) | 47.9 % [35.9, 61.5] | **91.2 %** [87.3, 95.0] | 36.6 % | 75.5 % / 22.8 % | 0.066 |
| Round 2 | 48.0 % | 89.9 % | 35.9 % | 75.9 % / 23.8 % | 0.059 |
| B2r (linear) | 47.9 % | 65.1 % | 30.4 % | 82.0 % / 26.1 % | 0.078 |
| Target | ≥ 75.9 % | ≥ 77.7 % | ≤ 20 % | ≥ 90 % | ≤ 0.05 |

1 of 5 targets met (V recall).

## 6. Scientific readiness
Not ready. The project is scientifically incomplete:
- V detection generalises across four independent datasets;
- S detection outside MIT-BIH-like data does not;
- in AF, 30–37 % of beats are falsely called S.

Most promising next step, for a new round with a new reserved benchmark: ambulatory AF training data (AF2)
combined with an S-preserving constraint and a canonical fiducial that does not cost V precision.
