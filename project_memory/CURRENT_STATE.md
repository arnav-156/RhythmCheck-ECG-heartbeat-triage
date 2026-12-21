> **Historical snapshot (round 5), kept unchanged below.** Superseded at closure (2026-12-21); the current state is
> `research/FINAL_PROJECT_CLOSURE_REPORT.md` and `project_memory/PROJECT_STATE.md`.

# Current State — round 5 COMPLETE (2026-12-18)

- **Model:** the round-5 model is S2, deployed in `models/`. The round-3 model is archived byte-identical
  in `models/round3/`.
- **S2** is B4 plus the ATR block (3 features) and the PDEV block (2 features); τ 0.95. It was accepted
  under rule option 1.
- **Development gain:** +0.0056 macro-F1; DS1 S recall 0.647 → 0.681.
- **L5-B MGH/MF:** failed the validity gate (detector Se 0.978), so it is unusable and was not run. There
  is no external S/V result this round.
- **L5-AF SHDB-AF** (run once, consumed): AF false-S 0.247, against 0.265 for round 3. Target ≤ 0.20
  missed.
- **D-CI:** bootstrap CIs were not computed.
- **Readiness:** engineering ready for a demo; the model is a research prototype. Deployment and the
  AI-use disclosure remain owner tasks.

---

# Current State — round 4 COMPLETE (2026-12-18)

- **Model:** round-4 model = round-3 model B4 (`models/` unchanged). No round-4 candidate passed the frozen
  rule (ledger).
- **L4 (VitalDB Arrhythmia, 473 subjects), single valid run:**
  - S recall outside AF 47.9 %;
  - V recall 91.2 %;
  - AF false-S 36.6 %;
  - capture 75.5 %;
  - dECE 0.066.
  - 1 of 5 targets met. **L4 is consumed.**
- **First L4 run:** invalid (loader timebase bug, A-L4TIME), disclosed and kept.
- **Readiness:** scientifically incomplete; not clinically usable. Deployment and the AI-use disclosure
  remain owner tasks.

---

# Current State — round 4 IN PROGRESS (2026-12-17)

- The round-3 model is still deployed (`models/`, unchanged, SHA-256 in `project_memory/SESSION_HANDOFF.md`
  history and `verification/`).
- Round-4 benchmark L4 is VitalDB Arrhythmia: 482 cases / 473 subjects, reserved and unseen.
- New development strata:
  - NH (Noise Holter DB): reproduces the external failures in development (AF false-S 0.28–0.31,
    V recall 0.69);
  - LONG (ltdb).
- Main mechanism found: a train/serve fiducial mismatch. 43 % of V beats are served misaligned
  (`PIPELINE_ERROR_ANALYSIS.md`).

---

# Current State — 2026-12-17 (end of round 3)

**Scientific status: INCOMPLETE.**
- The round-3 model is a modest gain on new patients and leads (European ST-T DB).
- It gives no gain on AF Holter data (Long-Term AF DB), where V recall misses its target.

**Engineering: release-ready, local commits not yet pushed until verified. Deployment: BLOCKED on the author.**

| Requirement | Status (round-3 model, locked benchmarks, each run once) |
|---|---|
| S recall ≥ 75.9 % | edb 80.0 % [70.9, 92.1] PASS (point) · ltafdb 88.9 % PASS |
| Review capture ≥ 90 % | edb 98.8 % @ 7.1 % PASS · ltafdb 98.8 % @ 37.1 % PASS (heavy load) |
| V recall ≥ 77.7 % | edb 93.0 % PASS · ltafdb 72.2 % [64.1, 81.1] **FAILED** |
| Calibration | edb decided-class ECE 0.056 → 0.016 FIXED · ltafdb 0.064 → 0.083 **REGRESSED** (Brier 0.351 → 0.093 improved) |
| AF false S | ltafdb 30.3 % (unchanged from round 2) **FAILED** |
| F recall | edb 18.9 % (round 2 19.8 %); not measurable on ltafdb |
| Tests | 49 pass (main env); new model verified in a clean torch-free venv (30-min 1.2 s, app 0 exceptions) |

## Deployed model (models/, commit 478d5cc)
- LightGBM `A2_lgbm_all_ctxrr`:
  - the round-2 `all_rhythm_af` features plus 9 CTXrr context features (`features.ctxrr_features`);
  - Predictor field `ctx=True`.
- CNN: the round-2 C2 weights, unchanged.
- Decision: argmax of the member mean. Display: vector scaling (`meta["vector"]`), via `Predictor.predict`.
- Review threshold τ = 0.94 (≥ 90 % capture in every dev CV seed).
- The round-2 model is archived byte-identical in `models/round2/`; round 1 is in `models/round1/`.

## Benchmarks
- DS2 and INCART are consumed (round 2).
- edb (L1) and ltafdb (L2) are consumed (round 3).
- **A next round needs a new untouched benchmark.**

---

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
