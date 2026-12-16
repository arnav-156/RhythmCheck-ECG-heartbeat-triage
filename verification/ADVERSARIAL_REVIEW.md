# Adversarial Review

Stance: assume the project is flawed; find out why. Findings ordered by severity.

## F1 — CRITICAL (open): S recall on unseen patients is far below target
- **Evidence:** DS2 S recall 0.208 (target ≥ 0.759); 95 % patient-bootstrap CI 0.09–0.87.
- **Reproduce:** `python -m scripts.evaluate` → `results/ds2_eval.json` → `model.per_record`.
- **Isolated:** record 232 holds 1,382 / 1,837 DS2 S beats; 68 found. Other records: 315 / 455
  (0.69). Excluding AF records and 232: 0.89.
- **Root cause:** S detection relies on prematurity *relative to the patient's own rhythm*
  (pre_local, pre_long, template distance). In 232 the S beats are the dominant rhythm
  (median pre_local 0.99) while the N beats follow long pauses (pre_local 2.54), so every
  record-relative cue points the wrong way. The B2 baseline (absolute RR) fails the same way
  (9 / 1,382), so it is a property of RR-based S detection on this record, not a bug.
- **Why tests missed it:** DS1 has no record with > 13 % S beats → grouped CV on DS1 cannot
  contain this regime. Our success criterion assumed DS1-CV would predict DS2.
- **Candidate fixes (not applied — would be fitted to the test set):** absolute P-wave
  morphology features (not record-relative); training data containing S-dominant rhythms
  (MIT-BIH SVDB, INCART); a rhythm-level detector for ectopic atrial rhythm. Evaluated next on
  an external database (svdb) without retuning.

## F2 — HIGH (open): S precision 0.10; false S alarms concentrate in atrial fibrillation
- 2,276 of 3,228 N→S errors come from AF/flutter records 222, 219, 210, 202, 221. The
  rr_irreg feature (built for exactly this) had a within-noise effect on DS1. AF is a rhythm,
  not a beat label; a beat classifier without rhythm context will keep confusing it.

## F3 — HIGH (mitigated): triage capture 72 % on DS2 vs. ≥ 90 % target
- τ chosen on DS1 (0.30) gives 99.6 % V capture but 28 % S capture. Raising τ helps little
  because the missed 232 S beats are predicted N with *high* confidence (confident and wrong —
  calibration is good on average, not per patient). Reported as FAILED for S3.

## F4 — MEDIUM (fixed): no warning under heavy noise
- 0.2 mV white noise on record 210 produced 40 phantom beats, V recall 9/25, and no warning.
- Root cause: the only quality heuristic counted atypical beats *predicted N*; noise beats got
  predicted ectopic. Fix: label-free noise index (15–40 Hz energy between QRS, threshold = DS1
  99.9th percentile) + raw flat-run detector. Regression tests `test_heavy_noise_raises_warning`,
  `test_flat_dropout_raises_warning`, and clean demos must stay silent.

## F5 — MEDIUM (fixed): train/serve mismatch in final training
- `train_final.py` silently ignored the `strong_reg` flag of the selected config → the deployed
  model would have differed from the cross-validated one. Caught by reading the code, not by a
  test. Fix: explicit kind assertion and flag. Lesson: deploy-path code needs the same scrutiny.

## F6 — MEDIUM (open, documented): DS2 was looked at before final selection
- Trap demo (LGBM-all on DS2) and the detector +P fix (232 pauses) used DS2 information.
  Model selection itself used only DS1. The detector fix is a standard Pan-Tompkins component
  and was neutral on DS1. Logged in DECISION_LOG; the clean protocol claim is therefore
  "classifier selection was DS2-blind", not "the whole system never saw DS2".

## F7 — LOW (open): impulse spikes
- Sparse 5 mV spikes add 7–9 phantom beats per minute without a warning (noise index is a
  robust median and ignores sparse impulses). Documented in model card.

## F8 — LOW (open): F and Q classes
- F recall 0.44 (+P 0.12), Q 1/7. Supports are tiny (DS1 F = 415, mostly 2 records). Not
  trustworthy; model card says so.

## Architecture challenge
- *Was the ensemble chosen because it works or because it is fancy?* The margin over LGBM alone
  is inside the pre-declared tie band and was decided by macro-F1 (0.696 vs 0.692). An honest
  reading: CNN and LGBM are near-equal; the ensemble adds little. LGBM alone is a valid simpler
  fallback. On DS2 the ensemble's V recall (0.94) is the clearest benefit.
- *Simpler alternative?* The linear baseline B2 is far worse on V (0.86 Se / 0.55 +P) and S
  precision. The added complexity buys V precision, not S.
- *Overlooked approach?* Rhythm-context models (sequence of beats, e.g. a BiLSTM over beat
  embeddings) are the most promising untested direction for both F1 and F2.

## Probes that passed
Inverted polarity, 50 Hz mains (0.3 mV), ×100 scaling + DC offset, 250 Hz resampled input,
noise-only input (no crash), malformed CSV (readable errors) — see `results/adversarial_probe.json`
and tests.

---
# Round 2 adversarial review (2026-12-16)

| # | Attack on the round-2 claims | Finding | Verdict |
|---|---|---|---|
| A1 | "INCART success is leakage" | INCART was reserved in DECISION_LOG before any round-2 run. Only headers were read before the freeze (commit 67d26fd). No INCART id is in `predictor.json` (test). INCART patients are not in MIT-BIH, svdb or afdb (different institution) | No leakage found |
| A2 | "INCART is easy, so 95 % S recall says little" | Plausible: round 1 already got 91.7 % and B2r 93.8 % S recall there. INCART S beats are mostly premature APCs. **The real INCART gain is S precision (16.9 → 27.7 %) and macro-F1 (70.6 → 77.5 %)**, not recall | Claim must be stated as such (README does) |
| A3 | "Moving svdb into development is benchmark shopping" | It was logged before any round-2 result, and its round-1 external number stays in the record. It is the key data change (H1) | Acceptable, disclosed |
| A4 | "The frozen rule's tie-break picked a model with *lower* DS1 S recall (64 % vs 73 % for R1)" | True: the rule optimises macro-F1 (precision-aware), and R1 has much lower S precision and V recall. The selected model's DS2 non-232 S recall is 86 % | Trade-off is real and documented |
| A5 | "Calibration regression hidden" | Reported in README, model card, app and VERIFICATION_REPORT_R2 (V21) | Not hidden; open issue |
| A6 | "B2r beats the model on DS2 S recall" | True (34 % vs 23 %), and on DS2 S average precision (0.17 vs 0.13). Reported | Open |
| A7 | "The AF warning fires on frequent PVCs" | True for 29 % of ectopy-heavy windows (dev). The message names both causes | Known limit |
| A8 | Portability | Windows CRLF checkout broke LightGBM model loading. Found and fixed during verification, with a regression test | Fixed |
| A9 | "Review target met by flagging more" | Review load rose to 23–29 %. On INCART capture 98.5 % at 22.9 %; on DS2 even τ = 0.95 reaches only 88.2 % capture at 65 % review load (`final_r2_ds2.json` triage_curve): the misses are confident N calls | Partly true; disclosed |
