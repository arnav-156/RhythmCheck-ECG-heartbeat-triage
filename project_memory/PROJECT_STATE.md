# Project State — 2026-12-16

## Status by requirement
| Requirement (brief / SUCCESS_CRITERIA) | Status |
|---|---|
| Upload CSV / WFDB, demo records, beat detection, 5-class classification, highlight, confidence, review flag | COMPLETE (tests + browser check; WFDB UI path PARTIAL) |
| "Research demo, not diagnostic" on page; Limitations / model card page | COMPLETE |
| Inter-patient DS1/DS2 split, minority recall reported | COMPLETE |
| Per-class P/R, confusion matrix, imbalance handling, calibration | COMPLETE |
| ≥ 2 baselines in one held-out table | COMPLETE (B0, B1, B2) |
| P1 V recall ≥ 77.7 % | COMPLETE (93.7 %) |
| P2 S recall ≥ 75.9 % | FAILED (20.8 % DS2; 66 % external svdb) |
| P3 beat baselines on macro-F1 | COMPLETE (0.647 vs 0.562; svdb 0.747 vs 0.552) |
| S1 temperature lowers ECE | PARTIAL (no-op, T = 0.99; ECE already 0.02) |
| S2 detector ≥ 99 / 99 | COMPLETE (99.91 / 99.02) |
| S3 triage capture ≥ 90 % | FAILED (72 % DS2; 87.5 % svdb) |
| Stretch: noise robustness | COMPLETE |
| README, requirements, download script, tests, "What failed" | COMPLETE |
| ≥ 8 meaningful commits | COMPLETE locally (not pushed — needs author's OK) |
| Live demo URL < 60 s | BLOCKED (needs author's hosting account) |

**Overall: INCOMPLETE against the success criteria** — S recall and triage capture targets not met.

## Final system
Pipeline in `rhythmcheck/pipeline.py`; model = mean of hybrid CNN (numpy-served) and
regularised LightGBM on scale-free features; T = 0.993; τ = 0.30. Artefacts in `models/`.
