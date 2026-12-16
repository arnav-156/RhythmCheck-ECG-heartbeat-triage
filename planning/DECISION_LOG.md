# Decision Log
| Date | Decision | Why | Evidence |
|---|---|---|---|
| 2026-12-16 | Lead MLII only | all 44 non-paced records have MLII as channel 0 except 102/104 (excluded anyway); literature standard | wfdb headers |
| 2026-12-16 | Exclude paced records 102, 104, 107, 217 | AAMI EC57 recommendation, literature standard | de Chazal 2004 |
| 2026-12-16 | DS1/DS2 split of de Chazal 2004 | the brief requires it | brief |
| 2026-12-16 | Model selection only via GroupKFold on DS1 | avoid test-set tuning leak | research §4.3 |
| 2026-12-16 | Python 3.13 global env, CPU torch | machine has no CUDA build; data is small | env check |
| 2026-12-16 | Streamlit UI | fast to build, free hosting (Streamlit Cloud / HF Spaces), works on phone | |
| 2026-12-16 | **Selection rule frozen before CNN results**: maximise balanced minority recall BMR = (S_se + V_se)/2 on DS1 grouped-CV OOF (mean over seeds); constraints S_ppv ≥ 0.20 and V_ppv ≥ 0.50 (prevents "flag everything"); ties within 0.02 BMR broken by macro-F1(N,S,V), then by deployability (no torch preferred). | Brief asks for minority-class recall; triage values sensitivity, but a flag-everything model is useless. Freezing the rule before seeing CNN numbers prevents post-hoc metric shopping. | results/cv_results.json |
| 2026-12-16 | Detector: |derivative| envelope, 5–20 Hz, T-wave + duplicate rejection (DS1-selected); signal-peak-level check (added after a DS2 observation, verified neutral on DS1). | see KNOWN_FAILURES #2-3 | experiments/scratch/detector_sweep.py |
| 2026-12-16 | DS2 was touched before final selection twice: trap demo (LGBM-all) and detector check. Neither changed model selection, which used DS1-CV only. | honesty | results/trap_demo.json |
