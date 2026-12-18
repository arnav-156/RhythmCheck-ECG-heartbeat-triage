# Round 6 experiment ledger (append-only; every run is recorded, including failures)

Plan and rule: `research/EXPERIMENT_PLAN_R6.md`, frozen in commit 344631e. One implementation note was
added in 12956a7, before any candidate ran.
Harness: `scripts/experiments_r6.py`. Results: `results/r6/cv_r6.json`. Rule output:
`results/r6/selection_r6.json`.

| # | ID | Track | Hypothesis | Change (single variable) | Seeds | Result | Decision |
|---|---|---|---|---|---|---|---|
| 0 | diag D-A / D-B | A, B | mechanism check (dev only) | none | n/a | D-A: ldp_z AUC 0.848 vs pre_local 0.807; filtered irregularity 0.813 vs rr_irreg 0.643. D-B: high-S template S share 0.200 → 0.005 with the slow rule | supports running A6, B6 |
| 1 | S2 (baseline re-run) | n/a | harness check | none | 0–2 | score 0.7687 (seeds 0.7654 / 0.7530 / 0.7878), exactly the round-5 S2 values for every shared key. New metrics: top-label ECE 0.005, Brier 0.085, log loss 0.188, NH all-strata e2e V precision 0.063, LONG e2e false V 53.3/h | harness valid; baseline B |
| 2 | A6_ldp | A | local-dispersion prematurity (Petrėnas-style) + ectopy-filtered irregularity + couplet density separate S from AF/sinus arrhythmia better than pre_local | + 3 LDP columns | 0–2 | score 0.7661 (−0.0027); all constraints pass; DS1 S recall −0.011, DS1 V precision −0.011, CORE AF false-S −0.004, NH AF false-S +0.000, high-S S recall −0.000, review −0.008; patient drops >0.10: S 0, V 2 | **rejected**: no acceptance option met (the strong D-A AUC gain did not carry over once the 72-feature model already had pre_local / CTXRR) |
| 3 | B6_pslow | B | building the PDEV template from the slowest quarter of regular beats removes S contamination of the template | PDEV template rule only | 0–2 | score 0.7671 (−0.0016); all constraints pass; DS1 S recall −0.016, high-S S recall −0.003, NH AF false-S +0.005, LONG e2e false V 49.9/h (−3.5) | **rejected**: no acceptance option met (cleaner template, D-B 0.200 → 0.005 S share, did not raise high-S S recall) |
| 4 | C6_naug | C | one nstdb em/ma noise copy (0/6/12 dB) per CORE record makes V/S calls robust on noisy strips | + noise-augmented CORE rows | 0–2 | score 0.7638 (−0.0050); fails C1 (DS1 V recall −0.011, svdb −0.014, LONG-ref −0.011), C2 (DS1 S precision −0.040), C5 (CORE AF false-S +0.027, NH +0.014), C7 (NH e2e V recall −0.026). Gains: high-S S recall +0.021, svdb V precision +0.031, LONG false V −5.8/h | **rejected** (constraints C1, C2, C5, C7) |
| 5 | D6_union | E | training on rows at the app detector's positions closes the fiducial gap | + CORE rows at detector positions | 0–2 | score 0.7645 (−0.0042); fails C1 (DS1 V recall −0.011, LONG-ref −0.012); LONG e2e false V 63.1/h (+9.8); NH e2e V recall −0.006 | **rejected** (constraint C1) |
| 6 | selection | n/a | frozen rule (plan §5) | none | n/a | 0 of 4 accepted; no combination run (needs ≥ 2); A6 ablations not run (only if A6 accepted) | **S2 stays deployed** |

Observation (not a decision input), corrected the same day: NH e2e S precision is 0.000 for S2 and every
candidate because NH S (`A`) labels are excluded as unreliable (A-NH, rounds 4-6 protocol), so no NH S call
can count as a true positive. It is NOT evidence that every S call there is false (the first wording of this
note said so, wrongly). C7's NH-S part is therefore vacuous and S precision is effectively checked on LONG
only. No decision changes: no candidate was accepted, and a vacuous check can only have passed a candidate.

| 7 | Track E attribution (`scripts/e2e_r6.py`) | E | where do e2e errors come from (S2 seed-0 full-CORE booster) | none | 0 | LONG V (64 095 refs): detector misses 715, fiducial loss 3 747, classifier loss 6 417, fiducial gain 541; false V: 1 737 extra detections, 3 720 fiducial, 2 180 classifier. NH false V calls are dominated by the noisy strata (N2: 9 400 extra-detection + 21 960 classifier false V vs 130 correct V). NH S rows use the excluded labels: descriptive only | diagnostic; feeds the critical review |
