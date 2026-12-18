# Next round priorities (written at the end of round 6, 2026-12-19)

Evidence: `research/ROUND6_CRITICAL_REVIEW.md` and `experiments/INDEPENDENT_TEST_REPORT_R6.md`.

## Before any experiment
1. **Fix the selection rule's measurement gaps.** Freeze these before results.
   - Drop or replace C7's NH S-precision term. NH S labels are excluded under A-NH, so the term is vacuous.
   - Pre-declare the false-V/h split: on N/S beats, on Q beats, on extra detections.
   - State whether each target needs the point estimate or the CI lower bound.
2. **Reserve a new external benchmark.** L6 is consumed: Icentia sample and CPSC 2021.
   - A different Icentia subject sample is not independent in kind (same device and population). Say so if
     it is used.

## Experiments, ranked
1. **Pre-classification signal-quality gating of detections.**
   - **Why:** on Icentia, 257 false V/h come from extra detections and 176/h from Q stretches, against 21
     true V/h.
   - **Hard constraints:**
     - clean-CORE V recall;
     - V recall inside noisy windows, reported separately ("noisy ⇒ Q" must not hide real V).
2. **AF transition handling.** Smooth AF context across onset and offset.
   - **Why:** false-S is 0.45 (Icentia) and 0.69 (CPSC) within 10 beats of a transition.
   - **Constraint:** S recall in non-AF windows next to AF.
   - **Not allowed:** an "AF ⇒ N" rule.
3. **Residual-based pre-screens for new features.** Use the AUC on S2's OOF residual, not the univariate
   AUC. A6 showed a univariate gain that S2 already captured.

## Engineering
- **24-h RAM:** peak is 1.84 GB against a 2 GB limit. Any new per-beat array needs a memory check first.
- **Owner tasks (still open):**
  - Streamlit Community Cloud deployment;
  - rewriting the AI-use disclosure;
  - emptying the Recycle Bin from the round-5 cleanup.
