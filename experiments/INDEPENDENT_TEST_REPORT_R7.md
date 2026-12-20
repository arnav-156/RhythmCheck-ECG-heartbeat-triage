# Round 7 independent test report (locked benchmark L7)

**Model under test: S2**, the deployed round-5 model, unchanged. No round-7 candidate passed the frozen rule
(`results/r7/selection_r7.json`, commit de49797) and none passed its own track, so S2 is the only model run.

- **Protocol:** `project_memory/ROUND7_PROTOCOL.md`. Reservation 7329747, detector gate 3b33c55. All three parts passed
  (`research/DATASET_RESERVATION_R7.md`).
- **Run:** once, 2026-12-20, through the app's own `analyze()`. 88 of 88 recordings, 2,100 hours, none excluded, no
  failed file. Outputs were stored before any metric was computed (git-ignored).
- **Results:** `results/r7/final_l7.json`. Intervals: 95 % patient bootstrap, 2,000 resamples.
- Everything here is **end to end**: the app's detector finds the beats, and missed beats count against recall.

## Result in short
| Target (bound-based, set beforehand) | Result | Met |
|---|---|---|
| V recall ≥ 0.80, lower bound (L7-V) | 0.915 (**0.583**–0.972), 8 patients with V | **no** |
| S calls inside AF ≤ 0.20, upper bound (L7-AF) | 0.255 (0.219–**0.295**), 50 patients | **no** |
| S calls in AF within 10 beats of a boundary ≤ 0.25, upper bound | 0.633 (0.584–**0.681**) | **no** |
| False V per hour in healthy people, against 10 (descriptive) | 5.4 (0.2–15.8) where labels exist; **65.6 (30.7–103.4) over all recorded time** | see below |

**S2 misses all three targets.** None of these numbers supports clinical use.

## L7-V: CPSC 2020 (10 patients, 244 h, wearable)
| Signal quality | Hours | V recall | V precision | False V/h | True V shown for review |
|---|---|---|---|---|---|
| all | 244.1 | 0.915 (0.583–0.972) | 0.424 (0.117–0.612) | 216 (95–376) | 0.971 |
| clean | 234.0 | 0.916 (0.590–0.973) | 0.476 (0.141–0.684) | 173 (67–322) | 0.971 |
| moderate | 8.6 | 0.885 (0.504–0.968) | 0.178 (0.028–0.273) | 1,024 (733–1,347) | 0.973 |
| heavy | 1.6 | 0.938 (0.577–0.972) | 0.079 (0.008–0.115) | 2,176 (1,840–2,552) | 0.981 |

- V recall does **not** fall in noise. False V rises 6 to 13 times. This is the same pattern as in development.
- Review share 0.316 (0.177–0.442). S recall 0.826 (0.597–0.975).
- **Attribution:** 7 false V/h lie on labelled S beats, 209/h on positions without a label. Normal beats are not
  labelled here, so "real normal beat" and "extra detection" cannot be separated (`NOT_MEASURABLE`).

| Patient | V beats | V recall | False V/h | Precision |
|---|---|---|---|---|
| A04 | 19,047 | 0.955 | 193 | 0.793 |
| A07 | 15,162 | 0.978 | 535 | 0.545 |
| A02 | 4,425 | 0.890 | 782 | 0.181 |
| A08 | 3,325 | **0.427** | 238 | 0.190 |
| A03 | 392 | 0.957 | 241 | 0.059 |
| A10 | 162 | 0.895 | 56 | 0.099 |
| A01, A05, A06, A09 | 0–2 | not informative | 73, 1, 59, 42 | ≤ 0.04 |

The pooled recall is carried by A04 and A07. **One patient in the six with at least 20 V beats loses more than half of
them.** That is why the lower bound is 0.583.

## L7-N: nsrdb (18 people without significant arrhythmia, 437 h)
| | Hours | False V/h | Of which on N beats | on extra detections |
|---|---|---|---|---|
| labelled time | 382.5 | 5.4 (0.2–15.8) | 1.7 | 3.7 |
| clean / moderate / heavy | | 4.4 / 228 / 3,018 | | |
| **all recorded time** | 437.5 | **65.6 (30.7–103.4)** | | |

- One recording (16272) gives 88 false V/h. The other 17 have at most 0.85/h.
- **The gap between 5.4 and 65.6 is a real defect, not only missing labels.** Amendment A-N1, written before the run,
  leaves unlabelled stretches out of the attributed rate. They hold 70,043 detections, of which 26,635 are called V.
  A look at five recordings afterwards (post hoc) shows why they have no labels: **the electrodes are off**. The
  signal is 0.02–0.05 mV peak to peak against 1.4–2.9 mV while worn. The detector adapts to that level, finds "beats" in
  the residue, and S2 calls about 40 % of them V.
- The noise index calls most of these stretches *clean*, because it compares noise with the QRS size of the whole
  recording. The app does warn that part of the recording is flat, but does not mark the affected beats.
- V recall here rests on 26 beats and is not a result. Review share 0.083.

## L7-AF: IRIDIA-AF (60 patients, 1,418 h; 50 with AF on day one; 2,080,611 AF beats)
S calls on beats inside an annotated AF episode. There are no beat labels: a few could be true premature beats.

| Where | S-call rate | Beats |
|---|---|---|
| all AF | 0.255 (0.219–0.295) | 2,080,611 |
| within 10 beats after onset | 0.654 (0.597–0.708) | 840 |
| within 10 beats before the end | 0.610 (0.544–0.673) | 770 |
| within 10 beats of either | **0.633** (0.584–0.681) | 1,610 |
| 10 to 80 beats away | 0.391 (0.337–0.440) | 10,832 |
| at least 80 beats away | 0.254 (0.218–0.294) | 2,068,169 |
| episodes of 30–1,000 beats / longer | 0.407 (0.302–0.467) / 0.255 (0.218–0.294) | 6,235 / 2,074,376 |
| episodes under 30 beats | `NOT_MEASURABLE` (none) | 0 |
| **outside AF**, within 10 beats of a boundary | 0.112 (0.087–0.140) | 1,537 |
| outside AF, at least 80 beats away | 0.050 (0.038–0.064) | 4,628,450 |

- AF burden below 10 %, 10–50 %, above 50 % of the day: 0.152, 0.306, 0.227.
- Patients differ widely: median 0.28, range 0.04–0.56. 15 of 50 are at or below 0.20.
- The boundary effect is larger than on AFDB (0.33), in line with Icentia (0.45) and CPSC 2021 (0.69). It concerns
  0.08 % of AF beats: removing it entirely would not change the overall rate.
- V calls inside AF: 0.048 (0.028–0.074).
- S recall near transitions is `NOT_MEASURABLE` here.

## Missing data, exclusions and changes
- No recording was excluded and no signal had missing samples.
- Amendments A-N1 and A-N2 were made before the run and after the gate.
- **Two analysis fixes after the run** (model outputs not recomputed):
  1. A matched beat could be counted in two noise strata; an assertion stopped the report before any number was
     shown. The reference beat's block now decides.
  2. After the first report, strata hours on nsrdb were found to include unlabelled time while the counts did not.
     Corrected: clean 3.9 → 4.4, moderate 134 → 228, heavy 1,337 → 3,018 per hour. The correction makes S2 look worse.
     No target and no pooled figure changed.

## Compared with earlier external results of S2
| | Icentia (R6) | CPSC 2021 (R6) | SHDB-AF (R5) | L7 |
|---|---|---|---|---|
| V recall | 0.807 (reference positions), 0.793 end to end | | | 0.915 (0.583–0.972) |
| False V/h | 480 | | | 216 (CPSC 2020), 66 (nsrdb, all time) |
| S calls in AF | 0.256 | 0.295 | 0.247 | 0.255 |

AF false-S is now 0.25–0.30 in four independent populations. It is a stable property of the model, not a sampling effect.
