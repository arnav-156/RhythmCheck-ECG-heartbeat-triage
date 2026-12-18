# Round 5 — Phase-0 Audit (state at 1457d11, 2026-12-18)

## 1. How the deployed model (round-3 B4) was trained
- **Data:** CORE = MIT-BIH DS1 (22 patients) + svdb (78 records), 235,603 reference beats.
- **Lead:** MLII where present, otherwise channel 0. Signals are resampled to 360 Hz, band-passed
  0.5–40 Hz, then reference annotations are refined ±50 ms to the local peak (`dsp.refine_peaks`).
- **Window:** −250…+450 ms (252 samples) per beat.
- **Features** (`features.extract`):
  - 72 handcrafted features: RR (pre/post/local/long ratios, upper RR quantiles), QRS morphology,
    a record-median template (correlation/distance/width ratio) and wavelet bands;
  - p_af, from a separate LightGBM AF model on scale-free RR statistics (round 2);
  - 9 neighbour-context features (CTXrr, round 3).
- **Classifiers:**
  - class-balanced LightGBM (`models/lgbm.txt`, 82 columns);
  - the round-2 1-D CNN on the raw window with RR / rhythm / p_af side inputs (`models/cnn.npz`,
    NumPy inference).
- **Decision and display:**
  - decision = argmax of the member mean;
  - display = vector scaling fit on development OOF;
  - review flag = not N, or confidence < τ = 0.94.
- **Reproducibility:** a clean-env refit is byte-exact (round 4).

## 2. What the model uses (LightGBM split gain by class, `models/lgbm.txt`)
| Class | Top features (share of that class's gain) | Reading |
|---|---|---|
| S | run_short 0.13, tmpl_qrs_corr 0.11, tmpl_dist 0.08, pre_long 0.06, tmpl_corr 0.05, post_pre 0.04, pre_q75 0.04 | **S = premature (vs long-run RR) + normal QRS (vs record template)**. No atrial-activity feature carries weight |
| V | tmpl_qrs_corr 0.18, post_pre 0.10, tmpl_dist 0.06, post_local 0.06, qrs_energy 0.05 | V = QRS unlike template + compensatory pause |
| N | pre_q90 0.19, tmpl_dist 0.19, pre_q75 0.11, post_pre 0.09 | N = not premature vs upper RR quantiles + template-like |
| F | qrs_max 0.33 | F is effectively a single-record (208) amplitude pattern |
| AF influence | p_af is not in any class's top 8 | AF enters through the same RR-irregularity features that define S. Under AF, "premature + normal QRS" holds for about a third of beats. **This is the mechanism of AF false S** |

## 3. Pipeline: training vs serving
| Stage | Training | Serving (app) | Consequence (round 4) |
|---|---|---|---|
| Beat positions | reference annotation, refined ±50 ms | `dsp.detect_beats` fiducial | 43 % of V beats are > 20 ms apart; e2e V recall falls on long records |
| Context | all reference beats of a record | detected beats, including extras and misses | 20 % of non-classifier e2e errors |
| Noise | clean CORE, mostly | any upload | extra detections in noise are called V |
| Template | median over the record | median over the upload | V-dense uploads get V-like templates |

## 4. Failed or closed experiments (do not repeat without a new hypothesis)
- **Round 2:**
  - RR-quantile context;
  - p_af as a soft feature;
  - absolute-RR AF model;
  - temperature on mixed pools.
- **Round 3:**
  - P-wave morphology features (raised AF false S);
  - P-derived context;
  - hierarchical N/abnormal → S/V/F;
  - BiGRU over beat sequences;
  - 4 calibration variants.
- **Round 4:**
  - AF1 atrial organisation (+0.004, too small);
  - AF2 NH pooled training (svdb S −0.029);
  - P1 SQI → Q;
  - P2 envelope-maximum canonical fiducial (V ppv −0.10);
  - V1 non-premature template;
  - S1 RR change-point episodes;
  - CAL1 AF-conditional vector scaling;
  - CAL2 Saerens EM (degenerate).

## 5. Reproducible findings
- V detection generalises: 89–93 % on edb, L4 and CORE; 72 % on ltafdb.
- AF false S is 30–37 % on ltafdb, NH and L4. Development CORE understates it (0.20).
- S outside MIT-BIH-like data is weak (L4 47.9 %, the same as a linear baseline).
- The fiducial mismatch is measured and label-free reproducible.

## 6. Open questions this round can answer with development data
1. Why did AF2 cost svdb S recall?
   - Candidate cause: NH strips not in AF contain unannotated or mislabelled premature supraventricular
     beats (the NH `A` symbol is unreliable), which teaches "premature + normal QRS = N".
   - Testable on NH directly (the prematurity distribution of NH-N beats in non-AF vs AF strips).
2. Can train/serve parity be obtained without changing the fiducial definition? Train on the detector's
   own fiducial for each reference-matched beat.
3. Can noise be handled by routing to review, which costs workload, instead of relabelling, which costs
   recall?
4. Does atrial-activity evidence help on non-premature S? Development has little of it (svdb only), so any
   claim stays weak until a benchmark tests it.

## 7. Prioritised task ledger
| # | Task | Why first |
|---|---|---|
| 1 | Reserve L5 + freeze protocol | Required before any experiment |
| 2 | AF2 failure analysis (NH label composition) | Most promising lead; cheap, analysis only |
| 3 | AF3 AF-regime-only augmentation (new hypothesis from 2) | Targets the AF failure without the S cost |
| 4 | P3 detector-fiducial training (train where you serve) | Biggest e2e V lever without a definition change |
| 5 | N1 noise → review routing (flag, don't relabel) | P1's recall cost removed by design |
| 6 | Combination of accepted single changes (only if two or more pass) | Directive: individual effects first |
| 7 | Calibration refit for the selected candidate | Required by the rule, not a separate track |
| 8 | Sustained-S atrial-evidence experiment (S2) | Weak development evidence; lowest expected value |
