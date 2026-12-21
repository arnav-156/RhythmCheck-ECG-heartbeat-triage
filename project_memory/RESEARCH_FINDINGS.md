> **Historical snapshot (round 4), kept unchanged below.** Superseded at closure (2026-12-21); the current state is
> `research/FINAL_PROJECT_CLOSURE_REPORT.md` and `project_memory/PROJECT_STATE.md`.

# Research Findings — round 4 (development data; L4 results in RESEARCH_REPORT_R4.md)

| Finding | Evidence |
|---|---|
| The clean-environment LightGBM "gap" is closed: a fresh clone rebuilt from raw WFDB in a new venv (lightgbm 4.7, numpy 2.5.5) reproduces the shipped booster exactly | max \|Δp\| 0.0, argmax 1.0 on 235,603 beats |
| A large dev AF stratum (Noise Holter DB, 16,154 N beats in AF) reproduces the external AF false-S failure (0.28 vs ltafdb 0.30); CORE's 2 AF records under-state it (0.20) | e0_B4.json |
| p_af is an irregularity detector, not an AF oracle: AUC 0.92 but 11.6 % AF at p_af > 0.9; 34 % of S beats sit at p_af > 0.5. Hard AF gating would delete true S | e12_core_B4.json |
| Training on AF-rich ambulatory data (NH) is the strongest AF lever found: NH AF false-S 0.28 → 0.18, NH V recall 0.69 → 0.75, but svdb S recall −0.029 | AF2 |
| Atrial-organisation features (TQ consistency) help slightly and safely (AF false-S −0.015 NH, −0.020 CORE) | AF1 |
| 43 % of V beats are served with a fiducial > 20 ms from the training fiducial; a canonical fiducial raises e2e V recall (LONG 0.82 → 0.86, NH 0.70 → 0.74) but costs V precision (svdb 0.78 → 0.68) | P2 |
| Noise-induced extra detections dominate false V in noisy strips (N2: 9,553 false V vs 161 true V); per-beat noise routing removes some but costs V recall | E0, P1 |
| Record templates from non-premature beats do not fix V misses in V-dense segments | V1 |
| RR change-point episode features do not help sustained S | S1 |
| Per-upload label-shift EM degenerates (collapses onto a rare class) on vector-scaled posteriors | CAL2 |
| VitalDB Arrhythmia labels AF-conducted beats S (157,262 of 160,777 typed AF beats); AAMI/MIT-BIH call them N. Cross-dataset S metrics need label harmonisation | A-L4MAP |

---

# Research Findings (round 2 first)

| Finding | Evidence |
|---|---|
| Training-set coverage, not features, was the main S lever: + svdb raised held-out DS1 S recall 51 → 73 % | cv_r2 R0 vs R1 |
| Upper-quantile RR context and p_af as soft features did not change S or AF false alarms | R2–R4 |
| Sustained SVT runs, aberrant S beats and non-premature S beats are not separable by RR context | svdb 865 / 861 / 822 analysis |
| RR-only AF detection confuses frequent ectopy with AF (29 % false alarms in ectopy-heavy windows) — matches literature (Kennedy et al.) | DS1 window analysis |
| An absolute-RR AF model learns "fast = AF" and would suppress SVT S beats | train_af v1 vs v2 |
| Temperature fit on a mixed-hospital dev pool sharpened probabilities (T = 0.795) and worsened ECE on new hospitals | final_r2_*.json |
| INCART S beats are easy for any premature-beat detector (B2r 93.8 % recall); the gain there is precision | final_r2_incart.json |
| LightGBM text models break on CRLF conversion (byte offsets) | V16 |

---
## Round 1 record (historical, kept verbatim)
# Research Knowledge (confirmed facts, with source)

| Fact | Source |
|---|---|
| DS1 beats N/S/V/F/Q = 45866/944/3788/415/8 (total 51021); DS2 = 44259/1837/3221/388/7 (49712) | computed locally from `data/cache/beats.npz`; matches Huang 2014 table (±1 beat) |
| 75 % of DS2 S beats (1382/1837) come from record 232 | computed locally |
| DS1 S beats concentrated in 209 (383), 201 (128), 220 (94), 223 (73) | computed locally |
| Random beat split inflates S recall 0.11 → 0.95, accuracy 0.936 → 0.993 for the same LightGBM | `results/trap_demo.json` |
| de Chazal 2004 VEB Se 77.7 %, +P 81.9 % | abstract, edepositireland.ie/handle/2262/17623 |
| Squared-derivative QRS envelope misses normal beats next to large PVCs (228: Se 0.86) | `experiments/scratch/detector_sweep.py` |
| Record 207 contains an unannotated ventricular-flutter episode → apparent detector FPs | MIT-BIH docs + sweep (207 +P 0.81) |
| Under GroupKFold on DS1, temperature fitted on other patients can *worsen* ECE for class-weighted LR | `results/cv_results.json` (A_lr_all 0.077 → 0.120) |
| MIT-BIH licence: ODC Attribution v1.0 (redistributing short excerpts with attribution is allowed) | PhysioNet project page |

## Round 3 (2026-12-17)
- **Calibration.** Decoupling the decision (balanced argmax) from the display (vector scaling) fixes calibration on new patients and leads: edb 0.056 → 0.016. It fails under the AF prior shift: ltafdb 0.064 → 0.083, though Brier improves 4×.
- **P-wave features.** P-region statistics help S vs V but are mistaken for AF f-waves: AF false S rises. A beat-level P feature cannot separate AF from ectopy.
- **Context features.** Neighbour-beat RR/template context gives a marginal development gain that did not transfer to AF Holter data.
- **Architectures.** Hierarchical S/V staging and a beat-sequence GRU did not recover sustained S. High-S development recall is 0.30–0.35 for every architecture.
- **F beats.** F is learnable within a patient (within-208 F recall 0.91) but not across patients with these data (edb 0.19).
- **AF development stratum.** The development AF stratum (DS1 AF beats) underestimated AF false S: 0.20 in development vs 0.30 on ltafdb.


## Round 5 (2026-12-18, development unless stated)
- **AF supervision vs S recall is a trade-off curve, not contamination.** NH weight 0 / 12 % / 25 % / AF2
  gives svdb S recall 0.684 / 0.664 / 0.659 / 0.655 against NH AF false-S 0.283 / 0.202 / 0.182 / 0.180.
  Keeping only AF strips recovers about a third of the S loss. The rest comes from AF-region N
  supervision, which overlaps mildly premature, high-p_af S beats.
- **The V fiducial mismatch is bimodal and per-record.** 43 % of V beats are served > 20 ms from the
  training position (p90 139 ms). Training at detector positions (P3) recovers e2e V recall (+0.024)
  but costs V precision (−0.09 to −0.10). This is the same signature as round 4's P2.
- **Noise drives false V.** e2e V ppv is 0.55 Clean, 0.03 N1, 0.004 N2. Teaching noise as Q (N3) makes
  the model call whole noisy strips Q (V recall N2 0.82 → 0.16). Strip context dominates beat
  morphology.
- **ATR and PDEV interact.** PDEV alone −0.0027; ATR alone +0.0042 (round 4); both +0.0056 (accepted).
  P deviation is informative only when atrial organisation separates AF from ectopy. Sustained S is
  not improved (high-S 0.342).
- **MGH/MF fails a detector-vs-reference timing gate** (Se 0.978): record-specific offsets and T-wave
  triggering in ICU/OR records. A label-free gate catches this before any label or prediction is read.
