# Round 7 experiment ledger (append-only; every run is recorded, including failures)

- Plan and rule: `research/EXPERIMENT_PLAN_R7.md`, frozen in 6ce02b2. Rule as code: `scripts/rule_r7.py`, cdc2e68.
- Harness: `scripts/experiments_r7.py`. Results: `results/r7/*.json`; each file stores its code revision, per-patient
  rows and intervals. Rule output: `results/r7/selection_r7.json`.
- Configs and manifest: `experiments/r7/README.md`.
- Seeds 0–2 everywhere. Development data only (CORE, NH, LONG, AFDB).

| # | ID | Track | Hypothesis | Change (single variable) | Result | Decision |
|---|---|---|---|---|---|---|
| 0 | audit | all | where do false V and AF false-S come from | none | extras sit between true beats; detector contrast separates noise V from true V (AUC 0.07, inverted); S-call rate 0.33 near AF boundaries against 0.21 in stable AF | supports A7, D7, B7 |
| 1 | S2 baseline | n/a | harness check | none | score 0.7687, equal to rounds 5 and 6; AFDB S calls near a boundary 0.330, all AF 0.212 | harness valid; baseline B |
| 2 | validator | A | event evidence separates heartbeats from noise events | LightGBM, 18 inputs, CORE at 5 noise levels | θ_A 0.050, θ_D 0.018; matched V kept 0.998 clean, 0.985 at 0 dB; extras removed (A) 0.38 clean, 0.76 at 12 dB, 0.81 at 6 dB, 0.63 at 0 dB, 0.39 at −6 dB (seed 0) | used by A7, D7 |
| 3 | A7_flag | A | a V call on a non-heartbeat can be named as such without losing V | low-validity V call → Q, still flagged | NH false V/h 699 → 587 (−16.1 %; diff −113, −136 to −91); V recall −0.001; LONG 52.0 → 46.9 | **rejected**: A1 needs −20 %. All other rules pass |
| 4a | D7_gate, first run | A | removing noise events first also repairs their neighbours | events below θ_D dropped | A1 −12.6 %; A5 failed on LONG (−0.009) | **invalid run**: harness applied the calibrator to temperature-scaled probabilities. Output kept as `D7_gate_INVALID_temperature.json` |
| 4b | D7_gate, corrected | A | same | same, same thresholds | NH false V/h 699 → 611 (−12.6 %); LONG 52.0 → 50.2; V capture −0.001 / −0.000; V recall +0.000 | **rejected**: A1. All other rules pass |
| 5 | B7_side | B | one-sided AF context stays valid next to a boundary | + mean p_af of next 20 and previous 20 beats | AFDB S calls near a boundary 0.330 → 0.333 (diff +0.003, −0.002 to +0.007); all AF 0.212 → 0.211; score 0.7679 | **rejected**: B1 |
| 6 | B7_past | B | causal form | previous 20 only | near a boundary +0.001 (−0.004 to +0.004); DS1 S recall −0.014; score 0.7668 | **rejected**: B1, B3 |
| 7 | selection | n/a | frozen rule | none | 0 of 4 pass; no track has a winner, so no combination | **S2 stays deployed** |

**Post hoc, descriptive only**
- `scripts/curve_r7.py` (after #3 and #4 were rejected): a validator threshold of 0.10 would give −22.5 % false V/h on
  NH at V recall −0.003. Read off the evaluation data, therefore a hypothesis and not a result.
- AF rows in CORE: 3,805 AF beats in 2 records, 49 transitions, 456 AF beats within 10 beats of a boundary. The two
  new columns correlate 0.94 with p_af.

**Changes to the harness after the first result** (criteria unchanged)
- `rule_r7.py`: rates marked NOT_MEASURABLE are skipped when per-seed rows are averaged (it crashed before).
- `experiments_r7.py`: temperature undone before calibration (run 4a); core metrics of the three seeds run in
  parallel (same numbers).

**Track C (sustained S):** no experiment. The audit gave no new testable hypothesis.
