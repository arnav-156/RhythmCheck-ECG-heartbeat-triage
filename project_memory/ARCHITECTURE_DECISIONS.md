# Architecture Decisions (ADR-style, newest last)

1. **Fixed outer pipeline** (resample 360 Hz → 0.5–40 Hz band-pass → detector → features →
   classifier → temperature → triage rule). Required by the product; only the classifier varies.
2. **Same R-peak refinement for training annotations and detector output** — avoids a train/serve
   alignment skew.
3. **Record-normalised, label-free features** (distance/correlation to the segment's median beat,
   RR relative to local/long medians). Legitimate at inference; large gain in DS1-CV.
4. **Detector envelope = |derivative|, not squared**, plus T-wave/duplicate rejection and a
   signal-peak-level check. See DECISION_LOG + EXPERIMENT_HISTORY E-det.
5. **Selection on DS1 GroupKFold only**; DS2 used once per finalist. Exception documented: the
   trap demo and the detector +P fix looked at DS2 (see KNOWN_FAILURES #3).
6. **Review flag = (predicted ≠ N) OR (confidence < τ)**; τ chosen on DS1 OOF for ≥ 90 % abnormal
   capture. Temperature scaling preserves argmax, so classification metrics are unaffected by
   calibration.
