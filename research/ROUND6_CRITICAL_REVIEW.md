# Round 6 critical review

Written after the single L6 run.

- **Purpose:** to say what round 6 does and does not show, where its own process was weak, and what should
  change next.
- **Sources:**
  - `project_memory/EXPERIMENT_LEDGER_R6.md`;
  - `results/r6/selection_r6.json`;
  - `experiments/INDEPENDENT_TEST_REPORT_R6.md`.

## 1. What round 6 established

1. **A beat-level external result exists for the deployed model.** Rounds 4 and 5 could not provide one:
   VitalDB was tested on the round-3 model, and MGH/MF failed its gate. On Icentia11k, S2 meets the S, V,
   capture and calibration targets at the point estimate. The subject-bootstrap CIs for S (75.3 %) and V
   (73.8 %) still reach below target, so this is not a confident pass.
2. **The AF false-S problem is the main unsolved accuracy failure.** It fails on two more independent
   populations: 25.6 % and 29.5 % against a ≤ 20 % target.
   - S2's per-upload blocks lower it by about 0.04 against round 3 on both components. The paired direction
     is consistent with round 5's SHDB-AF result.
   - Beats near an AF onset or offset are much worse: 0.45 on Icentia and 0.69 on CPSC.
3. **The end-to-end noise failure dominates practical use.** On Icentia, 480 false V calls per hour come
   against 21 true V per hour.
   - About 90 % of those calls fall on extra detections or Q-labelled beats (post-hoc breakdown, descriptive
     only).
   - In development, NH all-strata e2e V precision was 0.063, so it was a known weakness. L6 confirms it
     generalises.
   - This failure is not in the classifier's reference-position numbers (V precision 0.40). The review page
     should not show those numbers alone.
4. **No round-6 candidate improved S2.** All four were one-variable changes on 3 seeds. A6 and B6 broke no
   constraint and improved nothing; C6 and D6 broke V-recall constraints.

## 2. Why the candidates failed (evidence, not speculation)

- **A6 (local-dispersion prematurity):**
  - The diagnostic AUC gain (0.848 vs 0.807 for pre_local alone) did not carry over to a model that already
    has pre_local, CTXRR and ATR.
  - The information is largely redundant. A univariate AUC was the wrong pre-screen for a 77-feature model.
  - A better pre-screen is the AUC of the residual of S2's OOF logit.
- **B6 (slow-beat PDEV template):**
  - Template contamination fell from 20 % to 0.5 % S share on the high-S records.
  - High-S S recall did not move (−0.003).
  - So contamination was not the bottleneck on those records. The sustained-S records stay unseparable by
    any per-record reference, as round 3 found.
- **C6 (noise augmentation):**
  - It produced the gains the hypothesis predicted: high-S S recall +0.021, svdb V precision +0.031, LONG
    false V −5.8/h.
  - It also cost DS1/svdb V recall (−0.011/−0.014), S precision (−0.040) and AF false-S (+0.027).
  - One noise copy at 0–12 dB with unchanged labels teaches the model that noisy morphology is less
    informative. This is the "noisy ⇒ not V" shortcut the directive warned against, partly realised.
  - The gate correctly refused it.
- **D6 (detector-position rows):**
  - LONG false V rose by 9.8/h and V recall fell.
  - Doubling the rows with a slightly shifted fiducial seems to blur V morphology rather than teach
    invariance.

## 3. Weaknesses in round 6's own process

1. **A wrong ledger note, corrected.** I first read NH e2e S precision = 0 as "every NH S call is false".
   It is 0 by construction: NH S labels are excluded under A-NH. C7's NH-S part was therefore vacuous in
   rounds 4–6. The NH check silently measured nothing for S.
   - **Fix next round:** drop that term or replace it with a measurable one (LONG only). Declare it before
     results.
2. **The false-V/h definition is coarse.** The frozen e2e false V/h counts V calls on Q-labelled beats as
   false. That is defensible: an unclassifiable beat called V is a false alarm to a reviewer. But it mixes
   two failure modes. The split was computed post hoc.
   - **Fix next round:** pre-declare the split (beats labelled N/S, Q, extra detections).
3. **The S and V targets are point thresholds.** The protocol let "met" stand with CI lower bounds below
   target. Next round should say in advance whether a target needs the point estimate or the CI lower bound.
4. **CPSC beat labels were a surprise** (note N2). Reading the reservation more carefully would have shown
   them; they ended up supplementary. They are a valid second beat-level population, but they are now
   consumed.
5. **No combination or ablation was run.** This was correct under the rule (none accepted), but it means
   A6's redundancy hypothesis is untested.
6. **The RAM margin is thin.** The 24-h peak is 1.84 GB against a 2 GB limit (round 5: 1.81). Any feature
   that adds per-beat arrays will break it.

## 4. Threats to validity of the L6 result

- **Icentia annotation:** labels are semi-automatic with human correction. Q is 25 % of beats, and 130 of
  800 segments have more than 20 % unmatched detections. Part of the "extra detection" count may be beats
  that were never annotated in noisy stretches, not detector errors. This cuts both ways for e2e precision.
- **Icentia rhythm close marks** (note N1): 0.8 % of the AF-labelled N beats lie after a `)` close mark.
  Even if all of them were called S, AF false-S would move by at most 0.008.
- **CPSC subjects:** 1425 records come from only 105 subjects. The subject bootstrap accounts for this; the
  CIs are wide accordingly.
- **Population:** Icentia is a single-lead ambulatory patch population (Canada). It is still not a clinical
  population of the app's intended users, and no clinical claim follows.

## 5. What should change next round (ranked)

1. **Noise-aware detection, not noise-aware classification.**
   - **Lever:** most false V comes from detections in noise (257/h) and Q stretches (176/h). A signal-quality
     index that suppresses or flags beats before classification is the lever.
   - **Test:** NH per-stratum, with V recall on clean CORE as a hard constraint.
   - **Constraint:** it must not suppress real V in noise. Report V recall inside noisy windows separately.
2. **AF false-S at transitions:** a rhythm-context model whose AF probability is smoothed across onset and
   offset (transition beats are 0.45–0.69 false-S).
   - **Constraint:** do not turn "AF ⇒ N" into a rule.
   - **Test:** S recall in AF-adjacent non-AF windows as a constraint.
3. **Fix the rule's measurement gaps** before any experiment: the C7 NH-S term, the false-V split, and
   whether targets mean the point estimate or the CI.
4. **Benchmarks:** L6 (Icentia, CPSC) is now consumed. A round-7 external test needs a new reservation.
   Candidates were listed in `research/DATASET_RESEARCH_R6.md`.
