# Decision Log
| Date | Decision | Why | Evidence |
|---|---|---|---|
| 2026-12-16 | Lead MLII only | all 44 non-paced records have MLII as channel 0 except 102/104 (excluded anyway); literature standard | wfdb headers |
| 2026-12-16 | Exclude paced records 102, 104, 107, 217 | AAMI EC57 recommendation, literature standard | de Chazal 2004 |
| 2026-12-16 | DS1/DS2 split of de Chazal 2004 | the brief requires it | brief |
| 2026-12-16 | Model selection only via GroupKFold on DS1 | avoid test-set tuning leak | research §4.3 |
| 2026-12-16 | Python 3.13 global env, CPU torch | machine has no CUDA build; data is small | env check |
| 2026-12-16 | Streamlit UI | fast to build, free hosting (Streamlit Cloud / HF Spaces), works on phone | |
