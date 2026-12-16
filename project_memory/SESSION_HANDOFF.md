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
