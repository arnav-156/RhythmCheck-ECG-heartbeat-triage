# RhythmCheck: Round 5 research report

**Topic.** Domain generalisation and end-to-end reliability.
**Protocol.** `project_memory/ROUND5_PROTOCOL.md`, frozen in commit `f6fdc5a` before any experiment.
**Scope.** Every number below comes from development data, unless it is marked **L5**.

## 1. Summary
- **Candidates.** Five pre-registered candidates were tested with three seeds each: AF3, AF3b, P3, N3
  and S2. One ablation (PDEV only) was also run.
- **Selection.** The frozen rule was applied by code (`results/selection_r5.json`).
- **Outcome.** **S2 was accepted**, under option 1 with every constraint met. It is the round-5 model.
- **What S2 adds.** Two window blocks on top of the round-3 model, both computed per upload:
  - **ATR**: atrial organisation;
  - **PDEV**: P-region deviation from the record's own sinus-P template.
- **Size of the gain.** It is modest: +0.0056 macro-F1, against a +0.005 threshold. It comes from DS1
  S recall and precision (+0.035 / +0.037) and from fewer false S in AF (CORE 0.198 → 0.179, NH
  0.283 → 0.261).
- **Not confirmed.** S2 was designed for sustained, non-premature S, and it **did not** improve that
  group (high-S S recall 0.348 → 0.342).
- **Individual effects.** PDEV alone *lowers* the score (−0.0027). ATR alone scored +0.0042 in round 4.
  The pair works together.
- **Benchmark L5.**
  - The beat-level part (MGH/MF) failed the pre-declared label-free validity gate (detector Se 0.978
    against the 0.99 limit). Per the frozen rule it is **unusable**; it was not run.
  - The rhythm-level part (SHDB-AF) passed (Se 0.999) and was run once (section 9).
  - S2 AF false-S was **0.247**, against 0.265 for round 3. The target (≤ 0.20) was **missed**.

## 2. Phase 0: audit
See `research/AUDIT_R5.md`:
- training recipe;
- importance by class;
- train/serve differences;
- failed experiments by round;
- prioritised task ledger.

Main facts:
- S is detected from prematurity and RR context.
- AF satisfies that signature, which produces false S in AF.
- p_af has little direct weight in the model.
- The serving fiducial differs from the training fiducial for 43 % of V beats.

## 3. Phase 1: benchmark reservation
See `research/DATASET_RESERVATION_R5.md`, `benchmarks/r5_reservation.json`, `r5_manifest.json` and
`r5_timebase_check.json`.

**Selection.**
- **L5-B = MGH/MF:** beat-level; 250 ICU / OR / cath-lab patients.
- **L5-AF = SHDB-AF:** rhythm-level only; 93 Japanese Holter subjects with AF.
- Both were reserved by checksum before any label was read.

**Vocabulary audit.** Standard symbols; no label amendment.

**Amendment A-L5LEN (format only).** Two MGH headers declare signal length 0. The length is inferred
from the file size.

**Validity gate.**
- SHDB-AF passes (Se 0.9992, +P 0.995).
- MGH/MF fails (Se 0.978, +P 0.907).
  - 18 records have record-specific offsets of both signs, e.g. a constant −156 ms in mgh055 and
    T-wave triggering in mgh243.
  - There is no global timebase error. Re-aligning annotations to our own detector would be circular.
  - The threshold was not relaxed. **L5-B is unusable.**
- Round 5 therefore has **no new external S/V measurement**.

## 4. Phase 2: AF-aware learning (`project_memory/AF_RESEARCH.md`)

**A0 analysis.** Why did round 4's AF2 cost svdb S recall?
- NH N beats outside AF are premature with a normal QRS 3× as often as CORE N (0.031 vs 0.010).
- NH N inside AF looks like CORE N inside AF (0.107 vs 0.109).
- The S beats AF2 lost were mildly premature, with high p_af.

**Dose-response** (NH supervision weight vs svdb S recall vs NH AF false-S):

| Training | svdb S recall | NH AF false-S | Decision |
|---|---|---|---|
| B4 (no NH) | 0.684 | 0.283 | baseline |
| AF3: NH AF strips only (12 % of CORE N weight) | 0.664 | 0.202 | rejected (C2 by 0.0004) |
| AF3b: frozen weight 25 % (**doubles** NH weight; disclosure D-AF3b) | 0.659 | 0.182 | rejected (C2) |
| AF2, round 4 (all NH strips) | 0.655 | 0.180 | rejected (C2) |

**Conclusion.**
- Restricting to AF strips recovered about a third of the S loss.
- The rest is intrinsic: AF-region N supervision teaches "mild prematurity in an irregular context =
  N", which is also where real S beats sit.
- p_af was never used as a hard filter. Round 4 E1 showed that p_af > 0.9 is AF only 11.6 % of the time
  on CORE.
- The AF track closed after two rejections.
- AF-state detection was evaluated independently on L5-AF (beat-level AUC and record-level detection;
  section 9).

## 5. Phase 3: sustained / non-premature S (`project_memory/SUSTAINED_S_RESEARCH.md`)

**S2 hypothesis (new).** An ectopic atrial focus changes P morphology against the record's own *sinus*
P template.
- This is not a repeat of the GRU (round 3), the per-beat P features (round 2) or the RR episodes
  (round 4).
- ATR is included so that disorganised atrial activity is a separate state.

**Result.**
- Accepted overall: DS1 S recall 0.647 → 0.681, S ppv 0.359 → 0.396.
- High-S S recall did not improve (0.342).

**Interpretation.**
- The deviation feature helps isolated ectopy in DS1.
- In sustained ectopic rhythms the "regular-timing" template is itself built from ectopic beats. This
  is the limitation declared before the run.
- Sustained S remains the largest known S failure.

## 6. Phase 4: fiducial consistency (`project_memory/FIDUCIAL_ANALYSIS.md`)

**Measurement.**
- V: 43 % of beats are served > 20 ms from the training fiducial (p90 139 ms), systematically per record.
- N and S: 7 %.

**P3** (train on the detector's own positions):
- e2e V recall rises by +0.024 on both NH and LONG.
- But svdb V ppv falls 0.776 → 0.687 and LONG e2e V ppv falls 0.885 → 0.783.
- Rejected: recall bought with precision, the case the directive names.
- Round 4's P2 and round 5's P3 both confirm the mechanism; neither fixes it.

**Fiducial uncertainty as an input:** not built (reason in FIDUCIAL_ANALYSIS.md).

**Train/serve parity.** The exported model is verified by assertion: served inputs equal the training
matrix, and served probabilities match within 1e-6 (`scripts/train_final_r5.py`).

## 7. Phase 5: noise (`project_memory/NOISE_ANALYSIS.md`)

**Per quality stratum (B4, e2e).** V ppv: Clean 0.554, N1 0.026, N2 0.004. Noise detections are called
V.

**N3** (noise detections as training class Q):
- False V from noise falls 95 % and NH V ppv rises 0.063 → 0.392.
- But the model learned "noisy strip ⇒ Q": 79 k beats were called unreadable and V recall collapsed
  (N2 0.82 → 0.16). Rejected.
- The app keeps strip-level noise warnings. Beats are not silently discarded; Q calls are flagged.

## 8. Phases 6–7: end-to-end attribution, calibration

**End-to-end attribution** (`project_memory/END_TO_END_ANALYSIS.md`):
- B4's NH precision loss and LONG V recall loss are pipeline losses (noise, fiducial).
- S is a classifier problem.
- No candidate improved the complete application without a larger regression elsewhere.

**Calibration** (display only; the decision is unchanged):
- Vector scaling was refit on S2's OOF.
- τ is re-derived by the frozen rule (max over seeds of the smallest τ with OOF capture ≥ 0.90):
  0.94 → **0.95**.
- Dev OOF per seed: capture 0.901 / 0.904 / 0.904, review 0.197 / 0.228 / 0.219, decision-ECE
  0.006 / 0.009 / 0.005.
- NH decision-ECE: 0.059 (B4) → 0.055.
- No calibration experiment beyond the refit; the round-4 calibration track was closed.
- No consumed benchmark was used for fitting.

## 9. Final run: L5-AF (SHDB-AF), once
Source: `results/final_r5_l5.json`. Full table in `experiments/INDEPENDENT_TEST_REPORT_R5.md` section 3.

**Data.** 98 records, 93 subjects, 2.65 M AF beats.

| Model | AF false-S | Record median | V-call in AF |
|---|---|---|---|
| **S2 (round 5)** | **0.247** | 0.291 | 0.024 |
| round 3 | 0.265 | 0.302 | 0.022 |
| round 2 | 0.275 | 0.313 | 0.023 |
| B2r | 0.275 | 0.310 | 0.012 |

- **Target ≤ 0.20: missed.**
- **Direction.** S2's reduction against round 3 (−0.018) matches the development direction (NH −0.022).
- **AF rhythm model.** Beat AUC 0.940. Record-level AF detection under the pre-declared > 50 %-burden
  rule: Se 0.234, Sp 1.00. The rule misses paroxysmal AF.
- **Deviation D-CI.** The pre-declared bootstrap CIs were not computed (per-record outputs were not
  saved). The benchmark was not re-run.

## 10. Architecture comparison and ablations (development, mean of 3 seeds)

| Metric | B4 (round 3) | AF3 | AF3b | P3 | N3 | **S2** | S2 abl. (PDEV only) |
|---|---|---|---|---|---|---|---|
| score (macro-F1 NSV, DS1/svdb) | 0.763 | 0.769 | 0.771 | 0.748 | 0.763 | **0.769** | 0.760 |
| S recall DS1 / svdb | 0.647 / 0.684 | 0.642 / 0.664 | 0.637 / 0.659 | 0.621 / 0.697 | 0.642 / 0.686 | **0.681 / 0.683** | 0.636 / 0.682 |
| S ppv DS1 / svdb | 0.359 / 0.514 | 0.370 / 0.542 | 0.376 / 0.546 | 0.325 / 0.520 | 0.361 / 0.500 | **0.396 / 0.513** | 0.359 / 0.510 |
| high-S S recall | 0.348 | 0.320 | 0.318 | 0.411 | 0.353 | 0.342 | 0.341 |
| V recall DS1 / svdb | 0.929 / 0.887 | 0.927 / 0.884 | 0.927 / 0.883 | 0.926 / 0.886 | 0.913 / 0.874 | 0.920 / 0.887 | 0.916 / 0.889 |
| V ppv DS1 / svdb | 0.672 / 0.776 | 0.686 / 0.787 | 0.692 / 0.794 | 0.665 / 0.687 | 0.696 / 0.793 | 0.670 / 0.772 | 0.664 / 0.774 |
| within-208 F | 0.908 | 0.913 | 0.911 | 0.943 | 0.911 | 0.919 | 0.916 |
| AF false-S CORE / NH | 0.198 / 0.283 | 0.190 / 0.202 | 0.184 / 0.182 | 0.217 / 0.267 | 0.194 / 0.264 | 0.179 / 0.261 | 0.194 / 0.272 |
| e2e V recall NH / LONG | 0.703 / 0.820 | 0.690 / 0.826 | 0.683 / 0.825 | 0.727 / 0.844 | 0.569 / 0.828 | 0.700 / 0.829 | 0.695 / 0.826 |
| e2e V ppv NH / LONG | 0.236 / 0.885 | 0.282 / 0.868 | 0.300 / 0.869 | 0.226 / 0.783 | 0.539 / 0.888 | 0.230 / 0.872 | 0.232 / 0.880 |
| decision-ECE CORE / NH | 0.007 / 0.059 | 0.007 / 0.048 | 0.007 / 0.047 | 0.010 / 0.056 | 0.006 / 0.052 | 0.007 / 0.055 | 0.007 / 0.057 |
| review @ 90 % capture | 0.206 | 0.211 | 0.210 | 0.210 | 0.204 | 0.215 | 0.212 |
| patients V recall < 0.5 | 6 | 6 | 6.3 | 5.3 | 8.3 | 6.3 | 6 |
| Rule | — | ✗ C2 | ✗ C2 | ✗ C1, C2 | ✗ C1, C7, C8 | **✓ option 1** | ablation |

**Pareto view.**
- AF3b is the best AF/V-precision point, but it breaks svdb S recall.
- P3 is the best sustained-S and e2e V-recall point, but it breaks V precision.
- N3 is the best noise-precision point, but it breaks V recall.
- S2 is the only point that does not regress any constrained metric.

**Combination.** None was run: the protocol requires ≥ 2 accepted candidates.

## 11. Verification (`experiments/INDEPENDENT_TEST_REPORT_R5.md`)
- **Clean-environment refit:** identical predictions (max |Δp| 0.0).
- **Serving parity:** asserted.
- **Speed and memory:** 30-min latency 1.5 s; 24-h peak RAM 1.81 GB.
- **Robustness:** corrupted inputs handled; results deterministic.
- **Archive:** the round-3 model is archived byte-identical.
- **Tests:** 56 pass.

## 12. Limitations that remain
- **No validated external S/V benchmark this round.** L5-B failed its gate, so the beat-level gains
  (DS1, svdb) are development cross-validation only.
- **Small, dev-only gain.** The +0.0056 sits just above the frozen threshold.
- **Sustained S, the e2e V-precision loss in noise, and the V fiducial mismatch** are measured, but none
  of them is solved.
- **False S in AF** is reduced only slightly by S2. The candidates that cut it strongly (AF3/AF3b) cost
  S recall.
