# Round 6 experiment ledger (append-only; every run is recorded, including failures)

Plan and rule: `research/EXPERIMENT_PLAN_R6.md`, frozen in commit 344631e. One implementation note was
added in 12956a7, before any candidate ran.
Harness: `scripts/experiments_r6.py`. Results: `results/r6/cv_r6.json`. Rule output:
`results/r6/selection_r6.json`.

| # | ID | Track | Hypothesis | Change (single variable) | Seeds | Result | Decision |
|---|---|---|---|---|---|---|---|
| 0 | diag D-A / D-B | A, B | mechanism check (dev only) | none | n/a | D-A: ldp_z AUC 0.848 vs pre_local 0.807; filtered irregularity 0.813 vs rr_irreg 0.643. D-B: high-S template S share 0.200 → 0.005 with the slow rule | supports running A6, B6 |
| 1 | S2 (baseline re-run) | n/a | harness check | none | 0–2 | score 0.7687 (seeds 0.7654 / 0.7530 / 0.7878), exactly the round-5 S2 values for every shared key. New metrics: top-label ECE 0.005, Brier 0.085, log loss 0.188, NH all-strata e2e V precision 0.063, LONG e2e false V 53.3/h | harness valid; baseline B |
