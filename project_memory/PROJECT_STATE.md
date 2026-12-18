# PROJECT STATE (authoritative, compact). Updated 2026-12-19, round 6 complete

## Established facts (verified, reproducible)
- **Deployed model:** S2, round 5 (`models/`; commit 5b28f2a). Unchanged by round 6 (no candidate passed); files byte-identical to the round-5 release.
  - Components: LightGBM (round-3 config + ATR 3 + PDEV 2), round-2 C2 CNN, af_lgbm, vector scaling, τ 0.95.
  - Round 3 is archived byte-identical in `models/round3`.
- **Engineering:**
  - 67 tests pass, 1 skipped (round 6); fresh clone + clean serving venv: 65 pass, 3 skip (torch, round-3 results);
  - clean-env refit bit-identical (round 5); round-6 code output bit-identical to round 5 on all demos;
  - 30-min record 1.27 s; 24-h record peak RAM 1.84 GB (limit 2 GB: thin margin);
  - NumPy/SciPy/LightGBM serving.
- **External results:**
  - **S2 on L6 Icentia11k (round 6, run once, 800 subjects):** S recall outside AF 0.850 (CI 0.753–0.926),
    V 0.807 (0.738–0.866), capture 0.989, dECE 0.020; S precision outside AF 0.326, V precision 0.402;
    AF false-S 0.256 (0.224–0.286); e2e false V 480/h vs 21 true V/h (~90 % on extra detections / Q stretches).
  - **S2 on L6 CPSC 2021 (round 6, run once, 105 subjects):** AF false-S 0.295 (0.262–0.327); round 3 0.339.
  - S2 on SHDB-AF: AF false-S 0.247 (no CIs).
  - Round 3 on L4 VitalDB: S recall outside AF 47.9 %, V 91.2 %.
  - Round 3 on edb: S 80.0 %, V 93.0 %.
  - Round 3 on ltafdb: V 72.2 %, AF false-S 0.30.

## Development-only findings (patient-grouped CV on DS1 + svdb; not externally confirmed)
- S2 versus B4: macro-F1 +0.0056; DS1 S recall 0.647 → 0.681; high-S S recall 0.348 → 0.342 (not improved).

## Consumed / unusable data (never for new testing)
- **Consumed:** DS2, INCART, edb, ltafdb, VitalDB-L4, SHDB-AF, Icentia11k L6 sample (800 segments), CPSC 2021.
- **Unusable:** MGH/MF (failed validity gate).

## Rejected approaches (see research/AUDIT_R6.md §5)
- **Already tried:** AF reweighting with NH rows (AF2, AF3, AF3b), the hard AF gate, P features alone (A1),
  RR episodes (S1), GRU (A3), hierarchical (C1), SQI routing (P1), noise extras as Q (N3), the
  non-premature template (V1), canonical fiducial (P2), detector-position training (P3), AF-conditional
  calibration (CAL1), label-shift EM (CAL2).
- **Round 6 (all rejected by the frozen rule):** local-dispersion prematurity A6, slow-beat PDEV template B6,
  nstdb noise augmentation C6, detector-position training rows D6.

## Hypotheses (unverified)
- (Round 6 tested both earlier hypotheses. Template contamination is real (20 % S share) but removing it did
  not raise high-S recall (B6). Local RR dispersion is a strong univariate signal but redundant inside S2 (A6).)
- **Noise false V:** most long-Holter false V comes from detections in noise; a pre-classification SQI is the
  lever (critical review R6 §5).
- **AF transitions:** AF false-S is worst within 10 beats of AF onset/offset (0.45 Icentia, 0.69 CPSC).

## Unresolved problems
- AF false S (25–37 % externally).
- Sustained S.
- Noise-driven false V.
- V fiducial mismatch.

## Known limitations
- Not clinically validated.
- No live deployment yet (owner task).
- The AI-use disclosure needs the owner's rewrite.
- Missing data: fixed in round 6 (gaps kept, interpolated, adjacent beats flagged for review; > 5 % rejected).

## Round 6 status (complete)
- Reports: `experiments/INDEPENDENT_TEST_REPORT_R6.md`, `research/ROUND6_CRITICAL_REVIEW.md`; ledger
  `project_memory/EXPERIMENT_LEDGER_R6.md`; next steps `project_memory/NEXT_ROUND_PRIORITIES.md`.
- Branch `round6`; push status in `project_memory/RELEASE_STATUS.md`.
