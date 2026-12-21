> **Historical snapshot (round 5), kept unchanged below.** Superseded at closure (2026-12-21); the current state is
> `research/FINAL_PROJECT_CLOSURE_REPORT.md` and `project_memory/PROJECT_STATE.md`.

# Next Actions — 2026-12-18 (after round 5)

1. **Author:**
   - deploy (BLOCKERS.md);
   - rewrite the AI-use disclosure;
   - review the round-5 app Results section.
2. **Research** (round 6, only with a new reserved benchmark):
   - **Benchmark.** Find a beat-level external set whose reference beats pass the detector-validity gate
     before reserving it. MGH/MF failed (record-specific annotation offsets).
   - **AF false-S.** It is still 0.247 on SHDB-AF. AF3/AF3b cut NH AF false-S to 0.18–0.20, but cost
     svdb S recall (C2). They need an S-preserving mechanism, not a reweight.
   - **Final eval script.** It must save per-record outputs, so that the pre-declared CIs can be computed
     (D-CI lesson).
   - **Unsolved, with no pre-registered follow-up:** sustained S (high-S 0.342), noisy-strip V precision,
     and the V fiducial mismatch.

---

# Next Actions — 2026-12-18 (after round 4)

1. **Author:** deploy (BLOCKERS.md), rewrite the AI-use disclosure.
2. **Research (round 5, only with a new reserved benchmark):**
   - AF2 (NH-style ambulatory AF data in training) with a constraint that preserves svdb S recall;
     candidates are sample weighting and an S-recall-constrained threshold;
   - a canonical fiducial that keeps V precision (e.g. align only for the classifier's context
     features, or train on jittered fiducials);
   - S in non-premature atrial rhythms (SND, WAP/MAT): needs P-wave or atrial-activity evidence, tested
     on beat-labelled data;
   - check the remaining L4 label-convention questions with the dataset authors before reusing VitalDB
     conventions.

---

# Next Actions — 2026-12-17 (after round 3)

1. **Author:** deploy on Streamlit Community Cloud (BLOCKERS.md), add the URL to the README, then have the deployed app tested.
2. **Author:** rewrite the AI-use disclosure.
3. **Research (round 4, only with a new reserved benchmark):**
   - atrial-activity / f-wave analysis evaluated on beat-labelled AF data; the development AF stratum underestimated AF false S (0.20 vs 0.30 on ltafdb);
   - V recall on long ambulatory recordings;
   - P-wave delineation robust to P-on-T for sustained S;
   - class-conditional or prior-aware calibration under AF prior shift.

---

# Next Actions (priority order)
1. **Author:** deploy (BLOCKERS.md), add the URL to the README, check cold start on a phone, edit the AI disclosure.
2. **Reserve a new benchmark first** (e.g. European ST-T DB or LTAFDB subset) before any round-3 work.
3. **Calibration regression:** fit the temperature per source or on DS1-like data only; evaluate
   class-wise ECE. Must be decided on dev data only.
4. **Sustained / non-premature S rhythms:** P-wave delineation (presence, PR interval, P morphology vs
   the dominant P) or rhythm-onset modelling (sequence model over ±50 beats). Dev target: svdb 865/822.
5. **Aberrant S beats called V** (svdb 861): QRS-width-independent atrial cues.
6. **AF vs frequent ectopy:** atrial-activity features (f-wave energy in TQ segments) on top of RR.
7. **F-class regression** (DS2 44 → 17 %): include F recall in the selection constraints.
