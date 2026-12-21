# Decision History (newest first; full table with timing in planning/DECISION_LOG.md)

## Round 9: closure (2026-12-21)
- R9-1: No experiment, training, benchmark run or threshold change. Programme closed; S2 kept.
- R9-2: Documentation reconciled (closure report, consolidated ledger and registry, model card, README); stale files marked historical.
- R9-3: App wording only: model identity, class meanings, stronger electrode-off notice, round-7 results added, a round-8 row relabelled.

## Round 7 (2026-12-20)
- S2 retained: A7, D7, B7_side, B7_past failed the frozen rule. L7 (CPSC 2020, nsrdb, IRIDIA-AF) run once: all three targets missed.

## Round 6 (2026-12-19)
- S2 retained: A6, B6, C6, D6 failed the frozen rule. L6 (Icentia11k, CPSC 2021) run once. Missing-data policy added.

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


## Round 5 (2026-12-18)
- **R5-D1:** L5 = MGH/MF (beat-level) + SHDB-AF (rhythm-level).
  - Reserved and committed (f6fdc5a) before any label was read.
  - Protocol frozen in the same commit, before any experiment.
- **R5-D2 (disclosure):** AF3b's frozen weight doubled NH weight instead of reducing it (D-AF3b). Run as
  frozen; no post-hoc variant.
- **R5-D3:** six candidates ran: AF3, AF3b, P3, N3, S2, and the S2 ablation (not a candidate).
  - **Selection (by code, `results/selection_r5.json`):** S2 accepted (option 1, every constraint met).
    AF3 and AF3b rejected on C2, P3 on C1 + C2, N3 on C1 + C7 + C8.
  - Every track stopped by its rule. No combination was run: only one candidate was accepted.
- **R5-D4:** S2 exported as the round-5 model (`scripts/train_final_r5.py`).
  - Same LightGBM settings plus ATR (3) and PDEV (2) window blocks, computed per upload.
  - Round-2 C2 CNN and AF model unchanged. Vector scaling and τ refit on S2's dev OOF: τ 0.94 → 0.95.
  - Round-3 model archived byte-identical in `models/round3/`.
- **Honest scope of the gain:**
  - It is modest (+0.0056 against a +0.005 threshold).
  - It comes from DS1 S recall and precision and from AF false-S. It does **not** come from sustained S,
    the mechanism S2 was designed for (high-S −0.006).
  - Most of it is the ATR block: round 4's AF1 (ATR only) scored +0.0042. The PDEV-only ablation
    isolates PDEV's share.

- **R5-D5:** The final L5-AF run was done once. S2 AF false-S was 0.247 (target ≤ 0.20 missed); it is
  reported as produced.
  - D-CI: the pre-declared bootstrap CIs were not computed, and the consumed benchmark was not re-run.
  - The app's Results page and the docs now name round 5 as deployed.

## Round 8 (2026-12-20)
- S2 retained: G1, G2 and G3 failed the frozen rule. No limit changed afterwards.
- Track B not started (label count), Track C not pursued (no new hypothesis).
- BUT QDB kept sealed, since there was no gate to judge (amendment A-L8).
- Gate code kept as an unused option, because the order result (E0) and the tests are the starting point of a next attempt.
