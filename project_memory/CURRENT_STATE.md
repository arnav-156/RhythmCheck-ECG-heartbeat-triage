# Current State — 2026-12-16 (end of round 2)

**Scientific status: INCOMPLETE on the standard benchmark (DS2). Both original targets are met on the
fresh benchmark (INCART).**
**Engineering: release-ready. Deployment: BLOCKED on the author (needs a hosting login).**

| Requirement | Status |
|---|---|
| S recall ≥ 75.9 % | INCART 95.2 % PASS · DS2 23.4 % FAILED (record 232: 2.7 %; other 21 patients 86.2 %) |
| Review capture ≥ 90 % (S+V+F) | INCART 98.5 % @ 22.9 % load PASS · DS2 76.3 % @ 28.7 % FAILED |
| V recall preserved | INCART 89.3 % (r1 91.6) · DS2 95.7 % (r1 93.7) — OK |
| Macro-F1 improved, beats baselines | INCART 77.5 (r1 70.6, B2r 64.0) · DS2 68.4 (r1 64.7, B2r 63.5) — PASS |
| Calibration preserved | DS2 ECE 0.020 → 0.076, INCART 0.037 → 0.053 — **FAILED (regression)** |
| Tests | 41 pass (×3); clean venv 40 pass + 1 torch skip |
| Reproducibility | AF model and LightGBM dev-CV reproduced exactly in a clean venv; CNN not re-run there (needs torch) |
| Live demo | BLOCKED (author's Streamlit account) |

## Deployed model (models/, commit 67d26fd + LF rewrite)
- Mean of LightGBM (`all_rhythm_af`, 15 leaves) and CNN (side inputs `rr_rhythm_af`), trained on the
  100 dev patients.
- T = 0.795, τ = 0.68. Uses p_af from `models/af_lgbm.txt` (afdb, RR-only, scale-free).
- Round-1 model: `models/round1/`.

## Data roles
| Data | Role |
|---|---|
| DS1 + svdb | development |
| afdb | AF-model training |
| INCART | fresh benchmark (looked at once) |
| DS2 | historical holdout (3 looks) |

**No further development may use INCART or DS2 labels.** A round 3 needs a new reserved benchmark
(for example the European ST-T DB or LTAFDB), logged before any work starts.

---
## Round 1 record (historical, kept verbatim)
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
