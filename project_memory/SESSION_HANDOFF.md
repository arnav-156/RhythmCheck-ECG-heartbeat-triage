# Session Handoff — round 4 IN PROGRESS (2026-12-17)

Read first: `ROUND4_PROTOCOL.md` (frozen rule + amendments A-NH, A-E2E, A-P2/V1), `PIPELINE_ERROR_ANALYSIS.md`,
`EXPERIMENT_LEDGER.md` (round-4 section), `results/cv_r4.json`.

Done:
- Audit: HEAD 42e2140 clean, 49 tests pass, model SHA-256 recorded.
- Clean-env LightGBM reproduction is exact (max |dp| 0.0).
- L4 reserved and committed (c74d190, bb8f176). **No model has been run on L4.**
- E0/E1/E2 analyses.
- Experiment framework (`scripts/experiments_r4.py`) reproduces round-3 OOF exactly.

In flight / next:
- L4 `.vital` download: `python -m scripts.benchmark_r4 download` (resumable). Then run `manifest` and
  commit `benchmarks/r4_manifest.json` (aggregates only).
- Experiments: AF1 (CORE done), P2 (align + CNN retrain), V1 (REC2), P1 (SQI), CAL1/CAL2. For each, run
  `cv`, `ext`, `f208` in `scripts.experiments_r4`, then the selection rule.
- Never load L4 in development. A model runs on L4 only after the round-4 model is committed.

---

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
