# Round 6 experiment plan and selection rule (FROZEN before any candidate is trained)

**Baseline B** = S2, the deployed model. It is re-run in the round-6 harness (`scripts/experiments_r6.py`,
entry `S2`) so that every metric comes from the same code.
- **Harness check:** the re-run must reproduce the round-5 S2 CORE score (0.7687) within 1e-4.
- **If the check fails**, the harness is debugged; no candidate is run before it passes.

**Comparators:** B4 (round 3; `results/oof_r4/E_B4_lgbm.npy`) and the simple baselines of earlier rounds.
They are reported only.

## Common design (every candidate)
| Item | Value |
|---|---|
| Training data | CORE = DS1 + svdb (100 patients), as S2. C6 and D6 add *copies* of CORE beats; no new patients or labels |
| Split | GroupKFold(5, shuffle) by patient, seeds 0, 1, 2: the folds of rounds 2–5 (`r3_common.folds_for`). Copies of a patient's beats follow that patient's fold |
| Model change | LightGBM only, same hyper-parameters as S2. Ensemble partner: the frozen round-2 C2 CNN (OOF reused). Decision: argmax of the member mean; vector scaling refit on the candidate's OOF |
| Validation | CORE OOF (clean reference rows only); NH and LONG with deploy-like full-CORE fits (seeds 0–2) at reference and app-detector beats; within-208 F check |
| Primary metric | score = mean macro-F1 (N, S, V) over the DS1 and svdb strata (unchanged since round 2) |
| Secondary metrics | per-class recall, precision and F1; high-S S recall; CORE and NH AF false-S; NH/LONG e2e S/V recall and precision; NH per quality stratum (Clean / N1 / N2) e2e V recall and precision; decision-ECE, classwise ECE, top-label ECE, Brier, log loss; review fraction at 90 % capture; per-patient S and V recall changes |
| Budget | Each candidate ≤ 2 h CPU for CV; serving cost ≤ S2 + 20 % latency; 24-h peak RAM ≤ 2 GB |

## Candidates (one variable each against S2)
| ID | Track | Hypothesis (mechanism shown on dev data in `results/r6/diag_r6.json`) | Exact change | Falsified if |
|---|---|---|---|---|
| **A6_ldp** | A (AF vs S) | AF-conducted beats look premature only on a global RR scale. Judged against the *local* RR dispersion, with short-long couplets filtered (Petrėnas 2015), a PAC stays an outlier and an AF beat does not. D-A: single-feature AUC, true S outside AF vs AF-conducted N: ldp_z 0.848 against pre_local 0.807; filtered irregularity 0.813 against rr_irreg 0.643 (final code, short-segment window) | `features.ldp_features` (3 columns: ldp_z, ldp_irr_filt, ldp_couplets) added to the LightGBM | NH AF false-S falls by less than 0.03, **or** DS1/svdb S recall falls by more than 0.01 |
| **B6_pslow** | B (sustained S) | The S2 P template is built from the ectopic run itself in high-S records. D-B: 20 % of the template beats are S in high-S records (3 records > 20 %); with the slowest quarter of regular-timing beats, 0.5 % | `pdev_features(..., ref="slow")` replaces the PDEV template rule (same 2 columns) | high-S S recall rises by less than 0.05 |
| **C6_naug** | C (noise V) | Noisy N beats get V-like morphology because the LightGBM never saw noise with N/V labels kept. Training on noise-augmented copies (labels unchanged) teaches morphology under noise, never "noise ⇒ Q" (the N3 failure) | + 1 noisy copy of every CORE record: nstdb `em`/`ma` noise (random channel and offset, seeded per record) added at 360 Hz before the band-pass, SNR drawn per 30-s block from {0, 6, 12} dB; features at refined reference positions on the noisy signal | NH all-strata e2e V ppv rises by less than 0.02, **or** V recall in any NH quality stratum falls by more than 0.02 |
| **D6_union** | D (fiducial) | P2/P3 *replaced* the fiducial and lost V precision. Training on *both* the annotation position and the app-detector position of each beat should make the classifier tolerant to the serving offset while keeping the annotation-position decision boundary | + CORE rows at app-detector positions (`data/cache/core_detfid.npz`, built by `scripts/core_r5.py`; unmatched beats keep the reference position), with S2 blocks recomputed | mean NH/LONG e2e V recall rises by less than 0.02, **or** e2e V ppv falls by more than 0.02 |

**Implementation note** (recorded before any candidate run): `ldp_features` shrinks its window to
k = min(8, (n − 3) // 2) on short segments. It returns zeros only below 7 beats. 18 % of NH beats are in
strips shorter than 18 beats.

**Track E** (error attribution) is analysis, not a candidate (`project_memory/END_TO_END_ANALYSIS.md`,
round-6 section).

**Screening.** The candidates are feature or row changes that cost ≤ 2 h each, so each runs the full 3-seed
protocol once. No pilot-based tuning, and no hyper-parameter changes.

## Selection rule (frozen; B = S2; all numbers are means over seeds 0–2 unless stated)
**Constraints** (every one must hold):
- **C1.** V recall ≥ B − 0.01 on DS1, svdb and LONG-ref; V ppv ≥ B − 0.03 on DS1 and svdb.
- **C2.** S recall and S ppv ≥ B − 0.02 on DS1 and svdb.
- **C3.** F recall ≥ B − 0.02, and within-208 F ≥ 0.85.
- **C4.** decision-ECE ≤ 0.03 on CORE, ≤ 0.05 per database; classwise ECE ≤ B + 0.01; top-label ECE
  ≤ B + 0.01.
- **C5.** NH AF false-S ≤ B + 0.01; CORE AF false-S ≤ B + 0.02.
- **C6.** Serving: NumPy/SciPy/LightGBM; 30-min latency ≤ 10 s; 24-h peak RAM ≤ 2 GB (checked in
  verification).
- **C7.** e2e S ppv and V recall ≥ B − 0.02 on NH and LONG.
- **C8.** Patients with V recall < 0.5 ≤ B + 1.
- **C9 (review workload).** Review fraction at 90 % capture ≤ B + 0.02.
- **C10 (patient consistency).** Among CORE patients with ≥ 20 beats of the class, at most 3 with S recall
  falling by more than 0.10 against B, and at most 3 for V. The margin equals what S2 itself showed against
  round 3 when it was accepted (1 S, 3 V).

**Acceptance options** (at least one; options 2–5 and 7 also need score ≥ B − 0.005):
1. score ≥ B + 0.005 **and** every seed's score above B's same-seed score.
2. **AF:** NH AF false-S ≤ B − 0.03, CORE AF false-S ≤ B, and S recall on DS1 and svdb ≥ B − 0.01.
3. **V:** mean V recall (DS1, svdb, LONG-ref) ≥ B + 0.02.
4. **Sustained S:** high-S S recall ≥ B + 0.05.
5. **Noise:** NH all-strata e2e V ppv ≥ B + 0.02; e2e V recall in each NH stratum (Clean, N1, N2)
   ≥ B − 0.02; review at 90 % capture ≤ B + 0.03.
7. **Fiducial:** mean NH/LONG e2e V recall ≥ B + 0.02, with e2e V ppv ≥ B − 0.02 on both.

(Option 6, calibration, is not offered: there is no calibration candidate this round.)

**Decision procedure:**
- A candidate failing any constraint is **rejected for deployment**. It may still be reported as a research
  finding.
- **If ≥ 2 candidates are accepted:**
  - their combination (all accepted changes together) is run once, under the same rule;
  - it is picked if it passes and keeps every acceptance option its parts claimed;
  - otherwise the accepted single with the highest score is picked.
- **If one candidate is accepted,** it is the pick.
- **Ablation:** an accepted multi-feature candidate (A6) is ablated, one feature removed at a time. This is
  reported, not used for selection.
- **If none is accepted,** S2 stays deployed.
- The pick then needs C6 verification. The L6 final run comes after the pick is frozen and does not change
  it.

**Statistical note.** Seed-to-seed score SD of S2 is 0.014 (fold composition), so single-seed differences
are not interpretable. Option 1 therefore requires same-seed paired superiority. The final-run comparisons
are paired subject-bootstrap differences.
