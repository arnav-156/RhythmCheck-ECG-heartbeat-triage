# Experiment Ledger

Round 2: full table in `experiments/EXPERIMENT_REPORT_R2.md`; raw numbers in `results/cv_r2.json`.
Final held-out runs: `results/final_r2_incart.json`, `results/final_r2_ds2.json`, `results/noise_eval.json`.
Environment (round 2): as round 1. A clean venv with numpy 2.5.5 / LightGBM 4.7.0 reproduced
LightGBM results exactly.

Exact commands: README "Full reproduction".

---
## Round 1 record (historical, kept verbatim)
# Experiment History

Environment: Windows 11, Python 3.13.5, numpy 2.3.4, scikit-learn 1.7.2, lightgbm 4.6.0,
torch 2.10.0+cpu, wfdb 6.3.0, 12 logical CPUs, no CUDA. Data: MIT-BIH via scripts/download_data.py.

## Protocol for E1–E6 (model selection)
DS1 only (22 records, 51,021 beats). `GroupKFold(n_splits=5, shuffle=True, random_state=seed)`
with groups = record → pooled out-of-fold (OOF) predictions; seeds 0,1,2 (CNN: 0,1). Metrics
mean ± std over seeds. Cross-fitted temperature: T for fold k fit on the other folds' OOF.
Raw OOF probabilities: `results/oof/<config>.npy` (seeds × beats × 5). Table: `results/cv_results.json`.
Configs: `scripts/experiments.py::CONFIGS`. Reproduce: `python -m scripts.experiments <CONFIG>`.

## E-det — QRS detector (DS1 selection)
| Variant | DS1 Se | DS1 +P |
|---|---|---|
| squared energy, 5–15 Hz, 0.3·P98 (v1) | 0.9906 | 0.9910 |
| squared, 0.15 | 0.9975 | 0.9876 |
| abs, 0.3 | 0.9991 | 0.9786 |
| abs, 5–20 Hz, 0.3 | 0.9995 | 0.9819 |
| abs, 5–20 Hz, 0.3 + T-wave rejection (**selected**, v2) | 0.9990 | 0.9861 |
| wfdb XQRS | 0.9870 | 0.9872 |
| v2 + peak-level check (v3, after DS2 observation) | 0.9989 | 0.9862 |
DS2 (reported, not tuned): v1 0.9907/0.9982 → v2 0.9991/0.9871 → v3 0.9991/0.9902.

## E1–E6 results (DS1 grouped CV, mean over seeds) — see results/cv_results.json for ± std
| Config | S Se | S +P | V Se | V +P | F Se | macro-F1 | ECE raw | ECE temp |
|---|---|---|---|---|---|---|---|---|
| B0_majority | 0.000 | – | 0.000 | – | 0.000 | 0.316 | 0.101 | 0.001 |
| B1_lr_rr | 0.338 | 0.091 | 0.448 | 0.575 | 0.285 | 0.499 | 0.229 | 0.239 |
| B2_lr_rr_morph | 0.463 | 0.116 | 0.473 | 0.378 | 0.145 | 0.493 | 0.086 | 0.201 |
| A_lr_all | 0.560 | 0.120 | 0.539 | 0.591 | 0.228 | 0.557 | 0.077 | 0.120 |
| B_lgbm_rr_morph | 0.211 | 0.177 | 0.819 | 0.511 | 0.002 | 0.588 | 0.070 | 0.017 |
| B_lgbm_all | 0.316 | 0.250 | 0.908 | 0.787 | 0.067 | 0.697 | 0.038 | 0.006 |
| B_lgbm_all_w0 | 0.218 | 0.279 | 0.885 | 0.791 | 0.008 | 0.684 | 0.036 | 0.008 |
| B_lgbm_all_w05 | 0.243 | 0.250 | 0.903 | 0.779 | 0.043 | 0.684 | 0.039 | 0.009 |
| B_lgbm_invariant_reg | 0.555 | 0.230 | 0.861 | 0.757 | 0.395 | 0.694 | 0.017 | 0.010 |
| A_lr_invariant | 0.376 | 0.148 | 0.740 | 0.749 | 0.764 | 0.633 | 0.029 | 0.076 |
| B_lgbm_invariant | 0.397 | 0.289 | 0.907 | 0.807 | 0.094 | 0.720 | 0.039 | 0.010 |
| B_lgbm_ratios_rec | 0.362 | 0.253 | 0.877 | 0.782 | 0.013 | 0.695 | 0.048 | 0.012 |
| B_lgbm_all_reg | 0.499 | 0.234 | 0.900 | 0.711 | 0.231 | 0.690 | 0.009 | 0.008 |
| B_lgbm_all_irreg_reg | 0.525 | 0.234 | 0.896 | 0.712 | 0.184 | 0.691 | 0.011 | 0.010 |
| E_lr_all+lgbm_all | 0.415 | 0.233 | 0.823 | 0.724 | 0.096 | 0.675 | 0.033 | 0.044 |
| E_lr_all+lgbm_inv_reg | 0.602 | 0.245 | 0.747 | 0.693 | 0.265 | 0.671 | 0.029 | 0.029 |
| E_lgbm_all+lgbm_inv_reg | 0.412 | 0.276 | 0.910 | 0.787 | 0.134 | 0.714 | 0.007 | 0.006 |
| B_lgbm_invariant_irreg_reg | 0.582 | 0.240 | 0.861 | 0.725 | 0.344 | 0.692 | 0.019 | 0.013 |
| A_lr_all_irreg | 0.549 | 0.129 | 0.570 | 0.599 | 0.214 | 0.568 | 0.075 | 0.119 |
| C_cnn | 0.680 | 0.189 | 0.808 | 0.775 | 0.653 | 0.668 | 0.049 | 0.031 |
| E_cnn+lgbm_inv_irreg_reg | 0.635 | 0.229 | 0.838 | 0.775 | 0.505 | 0.696 | 0.019 | 0.020 |
| E_cnn+lgbm_all | 0.439 | 0.236 | 0.888 | 0.797 | 0.161 | 0.704 | 0.028 | 0.035 |
| C_cnn_norec | 0.553 | 0.129 | 0.703 | 0.636 | 0.610 | 0.580 | 0.100 | 0.087 |

## Hypothesis outcomes
- H-D (record-normalised features help): **accepted**. LR S 0.46→0.56, V 0.47→0.54; LGBM V 0.82→0.91.
- E6 imbalance (LGBM-all): none S 0.22 / sqrt 0.24 / balanced 0.32 → **balanced weighting kept**.
- H-S1/S2 (scale-free features + strong regularisation help S on new patients): **accepted**
  (LGBM S 0.32 → 0.56) with V precision cost (0.79 → 0.76).
- H-S5 (rr_irreg): small positive, within seed noise (+0.03 S, σ≈0.06) → **kept, weak evidence**.
- E7 calibration: temperature reduces ECE for LGBM (0.038→0.006) but **worsens** it for
  class-weighted LR (0.077→0.120): T learned on some patients transfers poorly to others.
- CNN ablation (no record-normalised side input): BMR 0.744 → 0.628 → **strongest evidence for H-D**.

## E8–E10 + external (final model, evaluated once)
| Set | S Se / +P | V Se / +P | macro-F1 | ECE | triage capture / review |
|---|---|---|---|---|---|
| DS2 reference beats | 0.208 / 0.103 | 0.937 / 0.827 | 0.647 | 0.020 | 0.720 / 0.179 |
| DS2 own detector (E8) | 0.200 / 0.098 | 0.946 / 0.846 | 0.649 | 0.022 | – |
| svdb external (78 pts) | 0.660 / 0.398 | 0.834 / 0.772 | 0.747 | 0.008 | 0.875 / 0.188 |
Noise (E9): bw harmless to 0 dB; ma at 0 dB → detector +P 0.84, V +P 0.57 (results/noise_eval.json).

## Round 3 (dev CV, same folds as round 2; details in experiments/EXPERIMENT_REPORT_R3.md)

| Exp | Result | Decision |
|---|---|---|
| D1/D1b/D2/D3/D4 | calibration variants; D2 fixes ECE but loses S/V recall | rejected |
| D5 | decision ECE 0.034 → 0.006 | **accepted** |
| A1 | P features: AF false S 0.212 → 0.252 | rejected (C5) |
| A2a | P + context: +0.009 as ensemble, ties A2b | not selected (tie-break) |
| A2b | RR/template context: +0.0050, every seed > 0, within-208 F 0.908 | **accepted** |
| C1 | hierarchical: −0.003, high-S −0.027 | rejected |
| A3 / A3e | GRU alone fails V; as third member +0.0005, high-S −0.026 | rejected |

**Locked runs:**
- edb: S 0.800, V 0.930, decided-class ECE 0.016.
- ltafdb: S 0.889, V 0.722, AF false S 0.303, decided-class ECE 0.083.


---

# Round 4 ledger (protocol: ROUND4_PROTOCOL.md; dev data only)

| ID | Question | Command | Result (dev) | Decision |
|---|---|---|---|---|
| R0 | Can a clean env reproduce the shipped round-3 LightGBM? | fresh clone; venv_train (lightgbm 4.7, numpy 2.5.5); `build_dataset`, `build_pool svdb/mitdb`; refit `A2_lgbm_all_ctxrr` | max \|Δp\| = 0.0, argmax agreement 1.0 on 235,603 beats | gap closed |
| FW | Does the round-4 framework reproduce round-3 OOF? | `python -m scripts.experiments_r4 cv B4_lgbm` | OOF and ensemble identical to round 3 (max \|Δ\| 0.0); score 0.7632 | baseline B4 fixed |
| E0 | Where do e2e errors come from? | `python -m scripts.e0_attrib_r4 models B4` | see PIPELINE_ERROR_ANALYSIS.md | analysis |
| E1 | Is p_af an AF-state oracle? | `python -m scripts.e12_core_r4` | AUC 0.92 on CORE but only 11.6 % AF at p_af > 0.9; 34 % of S beats at p_af > 0.5 | no hard AF gating |
| E2 | Why is V missed? | same | CORE: 70 % of missed V called S; NH: V-dense strips make V-like templates; LONG 15814: fiducial mismatch | → V1, P2 |
| AF1 | Do rhythm-level atrial-organisation features (TQ/P region consistency over 17/65 beats) cut AF false S? | `cv AF1_lgbm_atr`; `ext AF1_lgbm_atr` | CORE score 0.7632 → 0.7674 (+0.0042; every seed better: +0.0041/+0.0023/+0.0065); CORE AF false-S 0.198 → 0.178; NH AF false-S 0.283 → 0.268 (−0.015); V, calibration unchanged; LONG false-S rate 0.090 → 0.084 | **rejected** by the frozen rule: rule 1 needs +0.005, rule 2 needs −0.03 on NH. Directionally consistent, too small |
| P1 | Does per-beat signal-quality routing (noise_index of the 2.5-s block > CORE p99 → "unreadable", flagged) remove false V from noise-induced extra detections? | `python -m scripts.p1_sqi_r4` | SQI separates NH N2 from Clean beats (AUC 0.93; N1+N2 vs Clean 0.90). Routed: Clean 0.4 %, N1 14 %, N2 23 %. V ppv N1 0.026 → 0.027, N2 0.0038 → 0.0043; V recall N1 0.78 → 0.70, N2 0.82 → 0.74; false V from extra detections N2 9,566 → 7,365 | **rejected**: recall cost without a material precision gain. The extra detections called V sit in moderately noisy blocks, not only extreme ones. Strip-level noise warnings (already in the app) remain the right use of the index |
| V1 | Does a template built from non-premature beats (REC2 block) restore V separation in V-dense segments? | `cv/ext/f208 V1_lgbm_rec2` | CORE score 0.7636 (+0.0004); V recall DS1 0.929 → 0.940, svdb 0.887 → 0.889, LONG 0.888 → 0.891 (mean +0.006); NH V recall 0.693 → 0.696; DS1 S recall 0.647 → 0.626 (−0.020); within-208 F 0.905 | **rejected**: rule 3 needs mean V recall +0.02. The non-premature template does not fix NH's V-dense strips (V runs / late-coupled V are not premature) |
| P2 | Does a canonical fiducial (dsp.align_beats) for training annotations and served detections restore e2e V recall? | `python -m scripts.core_r4`; `devext_r4 build nh/long --align`; `cv/ext/f208 P2_align` (LightGBM + C2-architecture CNN retrained on aligned CORE) | CORE (ref = aligned): score 0.7632 → 0.7457 (every seed lower); svdb V ppv 0.776 → 0.680; high-S S recall 0.348 → 0.416; F 0.014 → 0.046. NH V recall ref 0.693 → 0.759, e2e 0.703 → 0.744; NH AF false-S 0.283 → 0.245. LONG V recall ref 0.888 → 0.859, **e2e 0.820 → 0.858**; LONG V ppv e2e 0.886 → 0.802 | **rejected** (C1: svdb V ppv −0.096; LONG ref V recall −0.029). Mechanism confirmed (e2e V recall rises where the mismatch was), but the envelope-maximum fiducial costs V precision |
| AF2 | Is AF false S a training-distribution gap? Add NH (Clean+N1, N and V beats) to training, subject-grouped CV over NH | `cv_nh AF2_nh` | CORE score 0.7632 → 0.7712 (every seed higher: +0.007/+0.012/+0.005); **NH AF false-S 0.283 → 0.180**; NH V recall 0.693 → 0.753, V ppv 0.394 → 0.574; NH decision-ECE 0.059 → 0.050; CORE AF false-S 0.198 → 0.182; V recall DS1 +0.017; **svdb S recall 0.684 → 0.655 (−0.029)**, DS1 S recall −0.016, high-S S recall 0.348 → 0.314 | **rejected** (C2: svdb S recall may fall at most 0.02). The largest AF and V gain of the round, bought with S recall on svdb |
| — | Track status after two consecutive rejections | protocol stopping rule | AF track (AF1, AF2) closed; pipeline track (P1, P2) closed | no AF3 / P3 |
| CAL1 | Does AF-state-conditional vector scaling (separate calibrators for p_af ≥ 0.5 / < 0.5; deployable, p_af comes from the signal) cut confidence error in AF? | `python -m scripts.cal_r4` | decision-ECE CORE 0.0070 → 0.0066; NH 0.059 → 0.053; NH-AF 0.135 → 0.127; Brier CORE 0.0858 → 0.0868, log loss 0.189 → 0.192 | **rejected** (rule 6 needs −0.003 overall and on NH-AF; overall −0.0004). Same direction everywhere but small; AF-strip confidence stays far off (0.13) |
| CAL2 | Does per-upload label-shift adaptation (Saerens EM on the upload's beats) fix calibration under prior shift? | same | **degenerate**: decision-ECE CORE 0.007 → 0.40, NH 0.059 → 0.38. Per record, EM collapses onto F or Q (e.g. record 101: true prior N 0.997, EM estimate F 1.0). Vector-scaled posteriors over-credit rare classes at tiny probabilities (p_F ≈ 0.004 vs prior 0.003), so p/prior is maximal for F on most beats; the MLE of the mixture proportions is degenerate | **rejected**; verified not a code bug (Alexandari et al. 2020 failure mode: EM needs bias-corrected calibration). Calibration track closed (2 rejections) |
| S1 | Do rhythm-episode features from RR change points (episode rate, length, onset/offset jump) recover sustained S runs? (New hypothesis: abrupt onset/offset separates SVT runs from sinus rate change; not P-wave or GRU) | `cv S1_lgbm_epi` | CORE score 0.7632 → 0.7605; high-S S recall 0.348 → 0.339; DS1 S recall 0.647 → 0.626 (−0.021); V, calibration unchanged | **rejected** (no rule met; C2 broken). Run starts are already captured by CTXrr; episode summaries add noise |
| — | Selection outcome | frozen rule (ROUND4_PROTOCOL.md) | No candidate met an acceptance option without breaking a constraint. Pareto: AF2 dominates on AF/V/NH but breaks C2 (svdb S recall −0.029); AF1 safe but below threshold | **round-4 model = round-3 model B4, unchanged** (models/ SHA-256 unchanged). Plateau reached: every track hit its stopping rule |
| L4-1 | Final run on L4 (round-4 = round-3 model) | `final_eval_r4 l4` at 8fb4345 | **INVALID**: detector Se 0.41; the annotation timebase was misread | disclosed; A-L4TIME |
| L4-2 | Final run on L4 after the label-free validity check (Se 0.993) | `final_eval_r4 l4` at d2050ec | S recall outside AF 47.9 % [35.9, 61.5]; V 91.2 % [87.3, 95.0]; AF false-S 36.6 %; capture 75.5 % / review 22.8 %; dECE 0.066. Round 2 is indistinguishable; B2r V 65.1 % | 1 of 5 targets met. L4 consumed |


---

# Round 5 ledger (protocol: ROUND5_PROTOCOL.md, frozen at f6fdc5a before any experiment; dev data only)

Selection is applied by code: `python -m scripts.experiments_r5 select` → `results/selection_r5.json`.

| ID | Question | Command | Result (dev) | Decision |
|---|---|---|---|---|
| L5-R | Reserve L5 before reading labels | `benchmark_r5 headers`, `reserve` | MGH/MF 250 records / 250 subjects (360 Hz); SHDB-AF 98 rhythm-annotated records / 93 subjects (200 Hz). Checksums committed | reserved (f6fdc5a) |
| A0 | Why did AF2 cut svdb S recall? | inline analysis (AF_RESEARCH.md) | NH N outside AF is premature with a normal QRS 3× as often as CORE N (0.031 vs 0.010); NH N in AF matches CORE N in AF (0.107 vs 0.109). The S beats AF2 lost are mildly premature (median pre_local 0.875) with higher p_af (0.64) | AF3 justified |
| FID | How far apart are the training and serving fiducials? | inline analysis (FIDUCIAL_ANALYSIS.md) | V: 43 % shifted > 20 ms, p90 139 ms, systematic per record; N/S: 7 % | P3 justified |
| AF3 | NH training beats from AF strips only | `experiments_r5 cv AF3_afonly` | score 0.7632 → 0.7692 (+0.006, every seed); NH AF false-S 0.283 → 0.202 (keeps 79 % of AF2's cut); CORE AF false-S 0.198 → 0.190; S ppv DS1 +0.011, svdb +0.027; V ppv +0.015/+0.011; **svdb S recall 0.6842 → 0.6638 (−0.0204)**; high-S −0.027; NH e2e V ppv 0.236 → 0.282 | **rejected** (C2 by 0.0004; options 1 and 2 met). Removing non-AF NH strips recovered 0.009 of AF2's 0.029 S loss. The remainder is the mildly premature, high-p_af region that AF-strip N legitimately occupies (A0 prediction) → AF3b |
| AF3b | AF3 with frozen NH weight = 25 % of CORE N weight (**disclosed D-AF3b: this doubles NH weight, ×2.0, contrary to its stated hypothesis**) | `cv AF3b_w` | score +0.008 (every seed); NH AF false-S 0.283 → **0.182**; CORE AF false-S −0.014; V ppv DS1 +0.020, svdb +0.017; NH e2e V ppv 0.236 → 0.300; **svdb S recall −0.025**, high-S −0.030 | **rejected** (C2; options 1, 2, 5 met). AF track closed (two rejections). Dose-response over NH weight (0 / 12 % / 25 % / AF2): svdb S recall 0.684 / 0.664 / 0.659 / 0.655 vs NH AF false-S 0.283 / 0.202 / 0.182 / 0.180. The S cost is intrinsic to AF-region N supervision, not only non-AF contamination |
| P3 | Train where you serve: CORE windows, features and context at the app detector's own positions; LightGBM + C2-architecture CNN retrained | `python -m scripts.core_r5`; `experiments_r5 p3` | e2e V recall NH 0.703 → 0.727 (+0.024), LONG 0.820 → 0.845 (+0.024); high-S 0.348 → 0.411; F 0.014 → 0.078, within-208 0.943; **svdb V ppv 0.776 → 0.687, LONG e2e V ppv 0.886 → 0.783**, DS1 S recall −0.025, S ppv −0.034; score −0.015 | **rejected** (C1, C2; rule 7 fails on V ppv). Mechanism confirmed a second time (P2, P3): matching the fiducial recovers e2e V recall. Both costs come from precision: shifted windows also make noisy N look like V. Fiducial track closed (no pre-registered follow-up) |
| N3 | NH N1/N2 noise detections (unmatched extras) as class Q training rows | `cv N3_noiseQ` | Noise extras called V 14 558 → 739; NH e2e V ppv (all strata) 0.063 → 0.392; Clean 0.554 → 0.615; **V recall: NH e2e 0.703 → 0.569 (Clean 0.71 → 0.59, N2 0.82 → 0.16)**; 79 k Q calls (real beats in noisy strips called unreadable); DS1 V recall −0.015; patients V < 0.5: 6 → 8.3 | **rejected** (C1, C7, C8; option 5 met). The model learned "noisy strip ⇒ Q", not "this detection is noise". Strip-level context dominates beat morphology. Noise track closed |
| S2 | P-region deviation from the record's dominant sinus-P template (PDEV) + atrial-organisation block (ATR), as pre-registered | `experiments_r5 s2` (first run crashed in the NH step on a column-index bug: cached NH/LONG matrices have 104 columns, not 108; fixed by indexing PDEV per matrix and rerun; CORE OOF identical by seed) | score 0.7632 → **0.7687** (+0.0056; seeds +0.003/+0.002/+0.012); **DS1 S recall 0.647 → 0.681, S ppv 0.359 → 0.396**; svdb S unchanged (−0.001); CORE AF false-S 0.198 → 0.179; NH AF false-S 0.283 → 0.261; LONG e2e V recall +0.009; within-208 F 0.919; decision-ECE 0.0068; **high-S S recall 0.348 → 0.342 (target mechanism not confirmed)**; patients V < 0.5: 6 → 6.3; review@cap90 +0.009 | **ACCEPTED** (all constraints; option 1). Exported as the round-5 model |
| S2-abl | Ablation (not a candidate): PDEV without ATR | `experiments_r5 s2 pdev_only` | score 0.7605 (**−0.0027** vs B4); DS1 S recall 0.636 (−0.010); high-S 0.342; CORE AF false-S 0.194 | Individual effects: ATR alone (round-4 AF1) +0.0042; PDEV alone −0.0027; ATR + PDEV (S2) +0.0056. PDEV only helps when the atrial-organisation context is present. Without it, a deviant P region is ambiguous between ectopy and AF, and it adds noise |
| R-CE | Clean-environment reproduction of the exported S2 LightGBM | fresh clone of 5b28f2a; venv_train (lightgbm 4.7.0, numpy 2.5.5); `build_dataset`, `build_pool mitdb/svdb`; refit as train_final_r5 | max \|Δp\| = 0.0, argmax agreement 1.0 on 235 603 beats. Model text: trees identical; 7 lines of the parameter footer differ in order (`gpu_device_id_list`) | reproduced |
| L5-AF final | Single final run on SHDB-AF (98 records, 93 subjects, 2.65 M AF beats), all comparators | `python -m scripts.final_eval_r5 l5 --workers 2` (15 126 s) | AF false-S: S2 **0.247**, round 3 0.265, round 2 0.275, B2r 0.275; record median S2 0.291; V-call in AF 0.024; p_af AUC 0.940; record AF detection Se 0.234 / Sp 1.00 (> 50 %-burden rule); detector Se 0.9992 | target ≤ 0.20 **missed**; S2 better than round 3 in the development direction. D-CI: no bootstrap CIs (not computed; not re-run). L5-AF consumed |
