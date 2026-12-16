# Session Handoff
Read in order: PROJECT_STATE → KNOWN_FAILURES → NEXT_ACTIONS → planning/DECISION_LOG.
Data is not in git: `python scripts/download_data.py [--external]`, then
`python -m scripts.build_dataset` (≈ 1 min) before any experiment.
Rules in force: select models with DS1 GroupKFold only; DS2 and svdb are report-only; run
experiment scripts sequentially (they share results/cv_results.json).
Training needs torch (CPU is fine); serving does not.
App: `streamlit run app.py` (launch config in .claude/launch.json).
