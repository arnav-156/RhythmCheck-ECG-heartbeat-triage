# Round 6 benchmark reservation (L6)

Reserved 2026-12-18. Files were downloaded from the PhysioNet open-data mirror and verified against the
published SHA256SUMS (curl resume + sha256 check per file; 0 failures). The record list and every
`.hea/.dat/.atr` checksum are in `benchmarks/r6_reservation.json`.

No annotation file had been parsed for labels when this reservation was committed. Selection
(`benchmarks/r6_selection.json`, commit 38f1216) used only file names.

| Component | Source | Selection | Records | Subjects | fs | Leads | Duration |
|---|---|---|---|---|---|---|---|
| **L6-B** | Icentia11k 1.0 (CC BY-NC-SA 4.0) | `random.Random(20261219).sample` of 800 of 11 000 patients; 1 seeded segment each | 800 | 800 | 250 Hz | 1 (`ecg`) | 932 h (≈ 70 min each) |
| **L6-AF** | CPSC 2021 1.0.0 (CC BY 4.0) | every complete record (`.dat/.hea/.atr`) in Training_set_I/II | 1425 | 105 | 200 Hz | 2 (`I`, `II`); lead II used (app rule) | 480 h |

## Independence from development data
Neither database has been used in rounds 1–5 for training, selection, calibration or evaluation (see
`research/AUDIT_R6.md` and `research/DATASET_RESEARCH_R6.md`).
- Icentia11k comes from a different device (CardioSTAT single-lead patch) and population.
- CPSC 2021 comes from a different (Chinese) clinical population and Holter hardware.

## Known limitations, declared before any label was read
- Icentia "S" annotations mean premature atrial beats. Sustained non-premature S (track B) cannot be
  tested on L6.
- About 24 % of Icentia beats are labelled Q (unclassifiable). They are excluded from the evaluation
  population and from the gate.
- Icentia segments (≈ 70 min) exceed the app's 30-min upload limit. Per the frozen protocol, one record is
  analysed as one upload: the pipeline itself has no length dependence beyond per-upload blocks. This is
  disclosed.
- CPSC 2021 beat annotations are expected to carry rhythm context but few non-N beat labels. It is used
  only for AF (rhythm-level) metrics.

## Next steps (protocol order)
1. Label-free detector validity gate G1–G4 → `benchmarks/r6_validity.json`.
2. Manifest (vocabulary, class counts, eligibility) for the valid components only.
3. The final run happens only after the round-6 pick is committed.
