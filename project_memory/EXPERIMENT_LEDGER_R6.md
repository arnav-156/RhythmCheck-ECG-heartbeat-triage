# Round 6 experiment ledger (append-only; every run is recorded, including failures)

Plan and rule: `research/EXPERIMENT_PLAN_R6.md`, frozen in commit 344631e. One implementation note was
added in 12956a7, before any candidate ran.
Harness: `scripts/experiments_r6.py`. Results: `results/r6/cv_r6.json`. Rule output:
`results/r6/selection_r6.json`.

| # | ID | Track | Hypothesis | Change (single variable) | Seeds | Result | Decision |
|---|---|---|---|---|---|---|---|
| 0 | diag D-A / D-B | A, B | mechanism check (dev only) | none | n/a | D-A: ldp_z AUC 0.848 vs pre_local 0.807; filtered irregularity 0.813 vs rr_irreg 0.643. D-B: high-S template S share 0.200 → 0.005 with the slow rule | supports running A6, B6 |
