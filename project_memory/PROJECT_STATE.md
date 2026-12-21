# PROJECT STATE (authoritative, compact). Updated 2026-12-21: PROJECT CLOSED

## Closure (round 9, 2026-12-21)
- **The research programme is closed** after eight research rounds and a final audit. No round 10 is planned.
- Final record: `research/FINAL_PROJECT_CLOSURE_REPORT.md`; ledger `project_memory/RESEARCH_LEDGER_R1_R8.md`; registry
  `project_memory/BENCHMARK_REGISTRY.md` (top table); model card `MODEL_CARD.md`.
- S2 verified byte-identical to `5b28f2a`; app inference unchanged (`python -m scripts.verify_closure_r9`).
- Verdict: no reliable general-purpose N/S/V classification on unseen patients has been shown. Clinical readiness: none.
- The sections below are the round-8 state, kept for history.


## Established facts (verified, reproducible)
- **Deployed model:** S2, round 5 (`models/`; commit 5b28f2a). Unchanged by rounds 6 to 8 (no candidate passed); files byte-identical to the round-5 release.
  - Components: LightGBM (round-3 config + ATR 3 + PDEV 2), round-2 C2 CNN, af_lgbm, vector scaling, τ 0.95.
  - Round 3 is archived byte-identical in `models/round3`.
- **Engineering:**
  - 67 tests pass, 1 skipped (round 6); fresh clone + clean serving venv: 65 pass, 3 skip (torch, round-3 results);
  - clean-env refit bit-identical (round 5); round-6 code output bit-identical to round 5 on all demos;
  - 30-min record 1.5 s; 24-h record peak RAM 1.59 GB (round 8; was 1.84; limit 2 GB);
  - NumPy/SciPy/LightGBM serving.
- **External results:**
  - **S2 on L8 (round 8, run once, description only):** ltstdb, 69 subjects: V recall 0.880 (0.827–0.940), S recall 0.904
    (0.806–0.963), V precision 0.303, non-V-label V calls 95.6/h (38.1–175.7; 82 % from 8 subjects). CinC 2017: V calls 345/h in
    normal, 3,121/h in noisy recordings. BUT QDB sealed, not run.
  - **S2 on L7 (round 7, run once, end to end, 95 % patient intervals; all three targets missed):**
    - CPSC 2020, 10 patients: V recall 0.915 (0.583–0.972), precision 0.424, false V 216/h (clean 173, moderate 1,024,
      heavy 2,176);
    - IRIDIA-AF, 50 patients with AF: S calls in AF 0.255 (0.219–0.295), 0.633 (0.584–0.681) within 10 beats of a
      boundary, 0.050 in stable non-AF;
    - nsrdb, 18 healthy: false V 5.4/h in labelled time, 65.6/h over all recorded time (electrodes off: S2 calls about
      40 % of residual "beats" V).
  - **S2 on L6 Icentia11k (round 6, run once, 800 subjects):** S recall outside AF 0.850 (CI 0.753–0.926),
    V 0.807 (0.738–0.866), capture 0.989, dECE 0.020; S precision outside AF 0.326, V precision 0.402;
    AF false-S 0.256 (0.224–0.286); e2e false V 480/h vs 21 true V/h (~90 % on extra detections / Q stretches).
  - **S2 on L6 CPSC 2021 (round 6, run once, 105 subjects):** AF false-S 0.295 (0.262–0.327); round 3 0.339.
  - S2 on SHDB-AF: AF false-S 0.247 (no CIs).
  - Round 3 on L4 VitalDB: S recall outside AF 47.9 %, V 91.2 %.
  - Round 3 on edb: S 80.0 %, V 93.0 %.
  - Round 3 on ltafdb: V 72.2 %, AF false-S 0.30.

## Development-only findings (patient-grouped CV on DS1 + svdb; not externally confirmed)
- Round 8: with 70 % of a recording dead, S2's V recall in the readable rest falls 0.954 → 0.68–0.78; removing dead events
  *before* feature extraction restores 0.950, hiding classes afterwards restores nothing. Gate G3 finds 99 % of natural dead time but
  only 41 % of injected electrode residue, and hides 4.5 % of V in NH N1.
- Round 7, NH: an event validator lowers false V/h by 16.1 % (flag) or 12.6 % (gate) with V recall unchanged. Below the
  frozen 20 %, so rejected. NH excludes 22,686 V calls on unreliable `A` labels from these rates.
- Detector misses 3.1 % of V beats in clean CORE.
- S2 versus B4: macro-F1 +0.0056; DS1 S recall 0.647 → 0.681; high-S S recall 0.348 → 0.342 (not improved).

## Consumed / unusable data (never for new testing)
- **Consumed:** DS2, INCART, edb, ltafdb, VitalDB-L4, SHDB-AF, Icentia11k L6 sample (800 segments), CPSC 2021,
  CPSC 2020 training set, nsrdb, IRIDIA-AF (60 patients of `benchmarks/r7_reservation.json`; the other 92 are the same
  population, so not a new kind of test).
- **Unusable:** MGH/MF (failed validity gate).

## Rejected approaches (see research/AUDIT_R6.md §5)
- **Already tried:** AF reweighting with NH rows (AF2, AF3, AF3b), the hard AF gate, P features alone (A1),
  RR episodes (S1), GRU (A3), hierarchical (C1), SQI routing (P1), noise extras as Q (N3), the
  non-premature template (V1), canonical fiducial (P2), detector-position training (P3), AF-conditional
  calibration (CAL1), label-shift EM (CAL2).
- **Round 6 (all rejected by the frozen rule):** local-dispersion prematurity A6, slow-beat PDEV template B6,
  nstdb noise augmentation C6, detector-position training rows D6.

- **Round 7 (all rejected by the frozen rule):** event validator as flag A7 and as gate D7 (A1: below −20 %); one-sided AF
  context B7_side and B7_past (no effect near boundaries; CORE has AF in 2 of 100 records).

- **Round 8 (all rejected by the frozen rule):** validity gates G1 (amplitude + recurrence), G2 (fixed limits), G3 (small learned
  window model). Do not combine "no electrode" and "too noisy" in one hiding decision again.

## Hypotheses (unverified)
- **Split validity decision (next):** "no electrode" may hide a class, "noisy" may only flag; amplitude and recurrence limits fitted
  jointly. Amplitude alone is unsafe (readable beats at 5 to 14 % of usual size exist). BUT QDB is sealed and can judge it.
- **Looser validator threshold (0.10):** −22.5 % on NH, read off the evaluation data.
- (Round 6 tested both earlier hypotheses. Template contamination is real (20 % S share) but removing it did
  not raise high-S recall (B6). Local RR dispersion is a strong univariate signal but redundant inside S2 (A6).)
- **Noise false V:** most long-Holter false V comes from detections in noise; a pre-classification SQI is the
  lever (critical review R6 §5).
- **AF transitions:** AF false-S is worst within 10 beats of AF onset/offset (0.45 Icentia, 0.69 CPSC).

## Unresolved problems
- AF false S (25–37 % externally; 25–30 % for S2 in four populations).
- Sustained S.
- Noise-driven false V.
- V calls on a disconnected electrode.
- No external proof of V recall ≥ 0.80 with a patient-level bound.
- V fiducial mismatch.

## Known limitations
- Not clinically validated.
- No live deployment yet (owner task).
- The AI-use disclosure needs the owner's rewrite.
- Missing data: fixed in round 6 (gaps kept, interpolated, adjacent beats flagged for review; > 5 % rejected).

## Round 7 status (complete)
- Reports: `experiments/INDEPENDENT_TEST_REPORT_R7.md`, `research/ROUND7_CRITICAL_REVIEW.md`,
  `research/{NOISE_AWARE_DETECTION,AF_TRANSITION_RESEARCH}_R7.md`, `verification/VERIFICATION_REPORT_R7.md`; ledger
  `project_memory/EXPERIMENT_LEDGER_R7.md`.
- Branch `round7`, fast-forwarded into `main` on 2026-12-20 with the owner's approval. Push status in `project_memory/RELEASE_STATUS.md`.

## Round 6 status (complete)
- Reports: `experiments/INDEPENDENT_TEST_REPORT_R6.md`, `research/ROUND6_CRITICAL_REVIEW.md`; ledger
  `project_memory/EXPERIMENT_LEDGER_R6.md`; next steps `project_memory/NEXT_ROUND_PRIORITIES.md`.
- Branch `round6`; push status in `project_memory/RELEASE_STATUS.md`.
