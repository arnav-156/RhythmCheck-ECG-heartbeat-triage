# Round 7 runs

| Item | Where |
|---|---|
| Configs (hyper-parameters, thresholds, columns) | `research/EXPERIMENT_PLAN_R7.md`; code in `scripts/experiments_r7.py` |
| Seeds | 0, 1, 2 |
| Code revision | `code_revision` in every `results/r7/*.json` |
| Train and validation patients | patient-grouped 5-fold on CORE (DS1 22 + svdb 78 records); fold lists in `results/r7/validator.json` (`seeds.*.folds`), same `folds_for(seed)` for B7 |
| Metrics, per-patient rows, intervals | `results/r7/{A7_flag,D7_gate,B7_S2,B7_side,B7_past}.json` |
| Event states | `results/r7/event_states.json` |
| Decision and reasons | `results/r7/selection_r7.json`, `project_memory/EXPERIMENT_LEDGER_R7.md` |
| Invalid run, kept | `results/r7/D7_gate_INVALID_temperature.json` |

Data (not in git): CORE, NH (Noise Holter DB), LONG (ltdb), AFDB. Checksums of the new AFDB signals were verified
against PhysioNet at download.

```
python -m scripts.events_r7 core|nh|long     # event features
python -m scripts.afdb_r7                    # AFDB boundary cache
python -m scripts.experiments_r7 validator | A7 | D7 | B7 S2 | B7 B7_side | B7 B7_past
python -m scripts.rule_r7
```
