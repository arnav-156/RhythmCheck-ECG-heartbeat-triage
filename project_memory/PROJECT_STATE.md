# PROJECT STATE (authoritative, compact). Updated 2026-12-19, round 6 in progress

## Established facts (verified, reproducible)
- **Deployed model:** S2, round 5 (`models/`; commit 5b28f2a).
  - Components: LightGBM (round-3 config + ATR 3 + PDEV 2), round-2 C2 CNN, af_lgbm, vector scaling, τ 0.95.
  - Round 3 is archived byte-identical in `models/round3`.
- **Engineering:**
  - 56 tests pass, 1 skipped;
  - clean-env refit is bit-identical;
  - 30-min record 1.46 s; 24-h record peak RAM 1.81 GB;
  - NumPy/SciPy/LightGBM serving.
- **External results:**
  - S2 on SHDB-AF: AF false-S 0.247 (no CIs).
  - Round 3 on L4 VitalDB: S recall outside AF 47.9 %, V 91.2 %.
  - Round 3 on edb: S 80.0 %, V 93.0 %.
  - Round 3 on ltafdb: V 72.2 %, AF false-S 0.30.

## Development-only findings (patient-grouped CV on DS1 + svdb; not externally confirmed)
- S2 versus B4: macro-F1 +0.0056; DS1 S recall 0.647 → 0.681; high-S S recall 0.348 → 0.342 (not improved).

## Consumed / unusable data (never for new testing)
- **Consumed:** DS2, INCART, edb, ltafdb, VitalDB-L4, SHDB-AF.
- **Unusable:** MGH/MF (failed validity gate).

## Rejected approaches (see research/AUDIT_R6.md §5)
- **Already tried:** AF reweighting with NH rows (AF2, AF3, AF3b), the hard AF gate, P features alone (A1),
  RR episodes (S1), GRU (A3), hierarchical (C1), SQI routing (P1), noise extras as Q (N3), the
  non-premature template (V1), canonical fiducial (P2), detector-position training (P3), AF-conditional
  calibration (CAL1), label-shift EM (CAL2).

## Hypotheses (unverified)
- **PDEV template contamination:** the PDEV template is contaminated during sustained ectopic atrial
  rhythms.
- **AF false S:** AF false S comes from prematurity being judged without the local RR dispersion.

## Unresolved problems
- AF false S (25–37 % externally).
- Sustained S.
- Noise-driven false V.
- V fiducial mismatch.
- No external beat-level S/V test of S2.

## Known limitations
- Not clinically validated.
- No live deployment yet (owner task).
- The AI-use disclosure needs the owner's rewrite.
- Missing-data gaps are classified without a flag (D1).

## Round 6 status
- Phase 0 audit done (`research/AUDIT_R6.md`).
- Benchmark L6 is being reserved: Icentia11k sample (beat-level) + CPSC 2021 (rhythm-level).
