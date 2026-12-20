# Round 8 protocol (FROZEN 2026-12-20, before any gate was built or scored and before any L8 label was parsed)

**Baseline B = S2**, the deployed model, unchanged in `models/`. Round 8 tests what happens *around* S2: whether a signal
validity gate stops it from naming "beats" where there is no readable ECG.

**Seen when this was written:** the round-7 baselines, the trace audit (`results/r8/audit_trace.json`), and sixteen 15-s
plots of natural low-amplitude stretches in afdb and ltdb. No gate output existed.

## 1. Audit findings that shape the design
- The detector's threshold is local (30 % of the 98th percentile of 2-s blocks) with a floor of 5 % of the recording's
  median. It re-scales itself to whatever is left when the heart signal disappears, so residue becomes "beats".
- `flat_fraction` only writes a warning. It is not connected to any beat, and residue above 1 % of the recording's range
  is not flat. `noise_index` divides by the QRS size of the whole recording, so dead signal looks clean.
- In injected electrode-off stretches (DS1) S2 shows 337 to 2,965 V calls **and 206 to 2,976 confident, unflagged N
  calls per hour**. A recording that is dead from start to end produced no warning in 22 of 22 records.
- **Amplitude alone is not safe.** afdb 05091 and 05121 contain readable heartbeats at 5 to 14 % of the recording's usual
  QRS amplitude. The round-7 idea ("far below the recording's own QRS amplitude is not a beat") would delete them.

## 2. Hypotheses
- **H1.** Low amplitude *together with* the absence of a recurring QRS shape separates electrode-off from low-voltage ECG.
- **H2.** Unreadable artefact can be recognised from shape recurrence, detector agreement and impulse contrast,
  without removing readable but noisy beats (NH class N1).
- **H3.** A small learned combination of the same measurements does better than fixed limits.
- **H0 (order).** When most of a recording is dead, the recording-level medians used by S2's features belong to the
  residue, so the readable part is also misclassified. Removing dead events *before* feature extraction repairs this.

## 3. Candidates (one factor each; no others will be run)
| Name | Rule | Fitted on |
|---|---|---|
| **G1 dead** | no-signal only: local amplitude far below the recording's reference **and** no recurring QRS shape, or no signal at all | limits from CORE (DS1 + svdb), clean and with injected failures |
| **G2 rules** | G1 plus an amplitude-independent "unreadable" rule: fixed limits on recurrence, detector agreement and contrast | as G1 |
| **G3 learned** | G1 plus a small gradient-boosted window model for "unreadable" | CORE as above and NH quality classes (N2 against Clean and N1), five patient-grouped folds; NH is scored out of fold, and the threshold of a fold comes from the other folds |

- Measurements use a 10-s window moved in 2-s steps, so a decision is local. They use no label and no absolute unit.
- Invalid stretches carry no class: the beat is shown as **unavailable** with a reason, is never counted as N, S or V, and
  stays in the review list. The model's original class is kept in the output for audit.
- Beats whose RR interval crosses an invalid stretch are flagged, as for missing samples (round 6 policy).
- The limits of G1 and G2 are the least strict values that keep at most 0.1 % of genuine beats of clean CORE inside
  invalid windows.
- **Order test first (E0):** with 70 % of a DS1 recording dead, compare V and S recall in the readable part for (i) S2, (ii) mask after
  S2, (iii) remove before feature extraction. (iii) is used if it raises pooled V recall, otherwise (ii).

## 4. Development data and units
CORE = DS1 (22 patients) and svdb (78). NH = 6,130 strips, 258 subjects, with expert quality classes. LONG = ltdb, 7 patients. AFDB =
natural dead and low-voltage stretches listed here by eye before any gate existed:
- **dead:** 04048 from 35,140 s to the end; 06453 from 33,210 s to the end; 08455 36,760–36,820 s; ltdb 14149 from 83,510 s to
  the end.
- **low-voltage but readable:** 05091 14,900–15,030, 16,450–16,750, 16,760–17,000 s; 05121 14,550–14,670 and
  14,870–14,980 s.

Everything is scored end to end through `pipeline.analyze`. Unit = patient; 2,000 patient resamples, seed 0; paired
differences against S2; matching 150 ms. NH `A` labels stay excluded from V precision and false V (round 4), and V calls on them
are reported apart. nsrdb and every other consumed set is not used for fitting or selection.

## 5. Metrics kept apart (never summed into one false-V figure)
electrode-off time found and time wrongly called off; shown V per hour inside dead stretches; confident N per hour inside dead
stretches; shown false V per hour in NH N2, N1 and Clean, split into "on a real beat" and "on no beat"; V recall by stratum;
genuine beats made unavailable (N and V apart); share of time still valid; events sent to review. Where part of a recording is
unlabelled, both the labelled-time and the all-recorded-time rate are given.

## 6. Development rule: all must hold
| | Criterion | Limit |
|---|---|---|
| D1 | injected electrode-off (8 kinds + whole recording): shown V/h and confident N/h | each ≤ 10 % of S2 pooled, and ≤ 20 % for every kind |
| D2 | natural dead stretches: time marked invalid | ≥ 95 % pooled |
| D3 | natural low-voltage stretches: time marked invalid | ≤ 5 % |
| D4 | genuine beats made unavailable, N and V each | CORE and LONG ≤ 0.5 %, NH Clean ≤ 1 %, NH N1 ≤ 3 % |
| D5 | V recall, candidate − S2 | NH Clean + N1 lower bound ≥ −0.02; CORE lower bound ≥ −0.01; LONG estimate ≥ −0.005 |
| D6 | V beats shown as V, flagged, or listed inside an invalid stretch | not below S2 by more than 0.005 in any stratum |
| D7 | valid time | CORE and LONG outside listed dead time ≥ 99 %, NH Clean ≥ 98 % |
| D8 | patients (≥ 20 V beats) whose V recall falls by more than 0.10, NH N2 apart | ≤ 2 |
| D9 | events needing review | not more than 1 point above S2 in CORE, LONG and NH |
| D10 | a 30-min recording; peak memory for 24 h | < 10 s; < 2 GB |

**Pick.** G1 if it passes. G2 or G3 replaces it only if it passes *and* lowers shown V calls not on a V label in NH N2 by at least
30 % with a 97.5 % interval below zero; if both do, the larger reduction wins. If nothing passes, S2 stays as it is.
Three seeds (0, 1, 2) for G3; a criterion must hold for the seed mean, and seed 0 is the one shipped.

**V beats in NH N2** (161 of 4,518) lie in strips the experts call unsuitable for manual or automatic reading. Making them unavailable
is the intended behaviour, but it is a loss and is reported as such, including recall over all strata.

## 7. Locked benchmark L8 (`research/DATASET_RESERVATION_R8.md`), run once with S2 and the pick
**Checks before any model runs:** L8-V detector sensitivity on N, S and V positions ≥ 0.99 pooled and ≥ 0.95 in 90 % of subjects; median
offset ≤ 50 ms in 95 % of subjects. L8-Q: annotation intervals lie inside the recording. A part that fails is not run.

**Safety conditions for shipping the pick (all needed):**
| | Condition |
|---|---|
| X1 | L8-V genuine beats made unavailable: upper bound ≤ 1 % |
| X2 | L8-V V recall, pick − S2: lower bound ≥ −0.01 |
| X3 | L8-Q class 1 and 2 time marked invalid: upper bound ≤ 5 % |
| X4 | L8-C recordings labelled normal, AF or other: share of time marked invalid, upper bound ≤ 3 % |
| X5 | L8-Q class 3 time: shown V calls per hour, pick − S2: upper bound < 0 |

**Targets (reported as met or missed, they do not block shipping):** class 3 time marked invalid, lower bound ≥ 0.50; confident N per
hour in class 3 time at most half of S2; L8-C noisy recordings: shown V per hour at most half of S2.

If a safety condition fails, S2 stays deployed unchanged and the gate is recorded as rejected. The gate is not adjusted and
rerun. If the development rule selects nothing, S2 alone is run on L8, as a description of the failure.

**Reading labels.** L8-V: AAMI mapping of earlier rounds; detections more than 3 s from any label on either side are
"unlabelled time" and are counted separately. L8-Q: consensus columns; 0 = unlabelled. L8-C: label per recording.

## 8. Track B: condition for starting
AF-transition experiments start only if non-consumed data with human beat labels offers **all** of: ≥ 30 patients with AF; ≥ 200 AF
boundaries from ≥ 20 patients; ≥ 100 labelled S beats within 10 beats of a boundary from ≥ 10 patients. The last one is
what makes "fewer false S" distinguishable from "S erased". Counted sources: CORE, NH, LONG, AFDB, and the label files of
1,000 Icentia11k patients not in the round-6 sample (seed 8). If it fails, the track stops.
## 9. Track C (sustained S)
Not pursued. The audit produced no new testable idea, and nothing about round 6's reasons for failure has changed.

## 10. Amendments
- **2026-12-20, A-FIT (before any gate was scored).** Seen: distributions of the measurements on clean and injected CORE
  cells. The fit needs genuine *attenuated* ECG as a counter-example, otherwise an amplitude limit alone would satisfy it. CORE
  recordings are therefore also injected with the readable signal scaled to 5, 10 and 15 % plus 10 uV white noise over the same 3
  min. Limits of G1: amplitude = 0.1 % quantile of clean CORE cells with beats; shape limits = the least strict values that
  keep at most 1 % of attenuated-ECG cells. Limits of G2: 0.1 % quantiles of clean CORE.
- **2026-12-20, CinC 2011** is not used at all (announced as development data in the reservation; the protocol's development
  list does not need it).
- **2026-12-20, A-G3 (before G3 was fitted or any gate scored).** Seen: measurement distributions of injected, natural dead and natural
  low-voltage stretches. Section 3 did not say how G3's threshold is set. Rule: the strictest-to-loosest scan stops at the
  most sensitive threshold whose genuine-beat loss on the *other* folds stays within half of the D4 limits (CORE 0.25 %, NH Clean
  0.5 %, NH N1 1.5 %) and within 1 % of attenuated cells. Model: LightGBM, 150 trees, 8 leaves, learning rate 0.05, at least 200 cells per leaf;
  inputs = the measurements of `validity.CELL_NAMES`; unreadable = injected electrode-off and NH N2; readable = clean and
  attenuated CORE, NH Clean and N1; every group has equal weight within its side, both sides equal weight.
- **2026-12-20, Track B gate: failed, the track does not start** (`results/r8/af_audit.json`).
- **2026-12-20, development outcome (CORE, injected failures, NH).** G1, G2 and G3 all fail D1; G2 and G3 also fail D4. Under
  section 6 nothing is picked and S2 stays, whatever LONG shows. No limit is changed and no candidate is added. LONG is run
  only if the computer has memory to spare (other work of the owner holds it); otherwise it is recorded as not run.
- **2026-12-20, A-L8 (after the development outcome, before any L8 class label was read).** Section 7 says S2 alone is then run on L8.
  Two changes:
  1. **L8-Q (BUT QDB) is not run and stays sealed.** It is the only set with sample-level expert quality classes, it exists to
     judge a gate, and there is no gate to judge. Files were downloaded for one record only; no annotation value was read.
     It remains reserved for a later round.
  2. **L8-V uses the first hour and the last hour** of each record instead of 4 h each, because the publisher's server
     delivers about 0.1 MB/s. The number of people, which sets the width of the intervals, does not change.
  The run is a description of S2. It tests no hypothesis of this round and no pass or fail is attached to it.
- **2026-12-20, A-OVL (positions only, before any L8-V class was read).** The first overlap test (runs of 12 identical beat intervals) failed
  its positive control: s20021 and e0113 shared almost none, while very regular rhythms matched by chance. It was replaced by
  the best correlation of beat-to-beat interval variation over 300 beats (`scripts/overlap_r8.py`). Nine of the ten declared
  overlaps score 0.985 or more; s20301 scores 0.90, so the test can miss a case. Excluded: the ten declared records and any
  other with 0.97 or more (one: s20051). 69 subjects remain.

