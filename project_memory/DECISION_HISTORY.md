# Decision History (newest first; full table with timing in planning/DECISION_LOG.md)

## Round 4
- R4-1: The round-3 artifact stayed frozen. The training gap was investigated by exact clean-env reproduction (closed).
- R4-2: L4 = VitalDB Arrhythmia (482 cases / 473 subjects), reserved and manifested before any model work. NH and ltdb are development only.
- R4-3: A-NH: NH `A` is unreliable, so NH is removed from the score and S metrics. A-E2E: C7 is measured on NH/LONG. A-P2/V1: canonical fiducial experiment; V1 redefined.
- R4-4: Every candidate (AF1, AF2, P1, P2, V1, S1, CAL1, CAL2) was rejected by the frozen rule. AF2 is the Pareto-best on AF/V but breaks C2 (svdb S recall −0.029). No rule was relaxed after the fact.
- R4-5: Round-4 model = round-3 model B4 (unchanged bytes). Plateau: each track hit its stopping rule.
- R4-6: A-L4MAP (before any L4 model run): AF = `AFIB/AFL`; S inside AF → N (AAMI); published labels reported as secondary.

## Round 2
- R2-1: Protocol frozen first: DS2 = previously inspected holdout; INCART reserved; svdb → dev; afdb for the AF model.
- R2-2: Selection rule frozen before results (mean stratum macro-F1; V ≥ .85, S prec ≥ .20, ECE ≤ .05; tie → high-S recall).
- R2-3: AF model v2 uses scale-free inputs only (v1 learnt "fast = AF").
- R2-4: Selected E = R6 + C2 by the rule (tie group of 6, statistically indistinguishable on score).
- R2-5: Hard AF gate rejected as default (−11 % real S); offered as an opt-in toggle that keeps beats flagged.
- R2-6: Irregular-rhythm warning: p_af > 0.7 in > 50 % of beats (DS1-window calibrated); N–N filtering rejected.
- R2-7: Model files are loaded from newline-normalised text and saved LF-only; `.gitattributes eol=lf`.
- R2-8: Round-1 model and noise results kept in `models/round1`, `results/round1`.

---
## Round 1 record (historical, kept verbatim)
# Architecture Decisions (ADR-style, newest last)

1. **Fixed outer pipeline** (resample 360 Hz → 0.5–40 Hz band-pass → detector → features →
   classifier → temperature → triage rule). Required by the product; only the classifier varies.
2. **Same R-peak refinement for training annotations and detector output** — avoids a train/serve
   alignment skew.
3. **Record-normalised, label-free features** (distance/correlation to the segment's median beat,
   RR relative to local/long medians). Legitimate at inference; large gain in DS1-CV.
4. **Detector envelope = |derivative|, not squared**, plus T-wave/duplicate rejection and a
   signal-peak-level check. See DECISION_LOG + EXPERIMENT_LEDGER E-det.
5. **Selection on DS1 GroupKFold only**; DS2 used once per finalist. Exception documented: the
   trap demo and the detector +P fix looked at DS2 (see KNOWN_FAILURES #3).
6. **Review flag = (predicted ≠ N) OR (confidence < τ)**; τ chosen on DS1 OOF for ≥ 90 % abnormal
   capture. Temperature scaling preserves argmax, so classification metrics are unaffected by
   calibration.

## Round 3 (2026-12-16/17)
- Reserved edb and ltafdb before experiments and froze the protocol (`e9e8f70`).
- Accepted D5 (decoupled calibration) and A2b (context features). Rejected A1, A2a (tie), C1, A3, A3e.
- Froze the model (`478d5cc`) before the locked runs, which were run once each. Results reported unedited; no retuning.
- See planning/DECISION_LOG.md for the full rows.

