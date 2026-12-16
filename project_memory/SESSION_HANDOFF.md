# Session Handoff — 2026-12-17 (round 3 complete)

**Round-3 commits:**
- `e9e8f70` preregistration;
- `9cff1f8` benchmark manifests;
- `0d97cd6` engineering;
- `99e2a09` dev experiments;
- `478d5cc` model freeze;
- `80f4713` L1 results;
- `e28369a` app and model card;
- `a7f528e` L2 results.

**Key documents:**
- `experiments/EXPERIMENT_REPORT_R3.md` (development, Pareto, selection);
- `experiments/INDEPENDENT_TEST_REPORT_R3.md` (locked runs);
- `research/RESEARCH_REPORT_R3.md`;
- `project_memory/ROUND3_PROTOCOL.md`;
- `project_memory/BENCHMARK_REGISTRY.md`.

**Do not:** re-run or tune on edb, ltafdb, DS2 or INCART.

**Gotchas:**
- Run scripts as modules (`python -m scripts.X`) and use `-W ignore` (wfdb deprecation noise).
- `results/oof_r3/` is git-ignored (135 MB) and reproducible with `scripts/experiments_r3.py`.

---

# Session Handoff
Read in order: CURRENT_STATE → BLOCKERS → NEXT_ACTIONS → planning/DECISION_LOG.md → planning/TASK_LEDGER.md.

Data is not in git:
- `python scripts/download_data.py --external --extra afdb incartdb`
- `python -m scripts.build_dataset`
- `python -m scripts.build_pool mitdb`
- `python -m scripts.build_pool svdb`

Rules in force:
- Development = DS1 + svdb grouped CV only (`scripts/experiments_r2.py`).
- DS2 and INCART are consumed: no development decision may use them.
- Run experiment scripts sequentially (shared `results/cv_r2.json`).
- Training needs torch (CPU); serving does not.
- App: `streamlit run app.py` (launch config `.claude/launch.json`, name `rhythmcheck`).
