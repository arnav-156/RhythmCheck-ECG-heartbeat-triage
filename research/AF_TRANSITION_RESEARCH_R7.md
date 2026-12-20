# Round 7, Track B: AF transitions

Development data only. Candidates and rule frozen in 6ce02b2. Results: `results/r7/{B7_S2,B7_side,B7_past}.json`.

**Result: both candidates are rejected. Neither changes S2 near an AF boundary.**

## 1. The problem
S2 reads the AF probability (p_af) from RR windows centred on the beat. Next to an onset or an end, half of the window
belongs to the other rhythm. On AFDB (23 records, 547,953 AF beats) p_af averages 0.61 at the boundary and 0.88 in
stable AF, and S2 calls more irregular beats S.

| AFDB, S2 (seed mean) | S-call rate | AF beats |
|---|---|---|
| within 10 beats after onset | 0.346 | 2,757 |
| within 10 beats before the end | 0.344 | 2,707 |
| within 10 beats of either | 0.330 | 5,267 |
| at least 80 beats from both | 0.210 | 516,407 |
| episodes shorter than 30 beats | 0.616 | 484 |
| all AF | 0.212 | 547,953 |

Boundary beats are 1 % of AF beats. Repairing them completely would lower the overall AF false-S by about 0.001.
**The larger problem is the 0.21 in stable AF, not the boundaries.**

## 2. Candidates
| | Extra input | Causal? |
|---|---|---|
| B7_side | mean p_af of the next 20 beats and of the previous 20 beats | **No.** It needs about 20 s of ECG after the beat |
| B7_past | mean p_af of the previous 20 beats | Past side only, but p_af itself uses a centred window, as in S2 |

S2 as deployed is already non-causal: it analyses finished recordings. Neither form may be used in a live monitor.
Neither says "AF means N": they only add context, and S recall outside AF is a separate rule.

## 3. Results
| Metric | S2 | B7_side | B7_past |
|---|---|---|---|
| S calls within 10 beats of a boundary | 0.330 | 0.333 | 0.331 |
| paired difference (97.5 % bounds) | | +0.003 (−0.002 to +0.007) | +0.001 (−0.004 to +0.004) |
| after onset / before the end | 0.346 / 0.344 | 0.350 / 0.345 | 0.348 / 0.343 |
| episodes < 30 beats | 0.616 | 0.616 | 0.620 |
| all AF, AFDB | 0.2116 | 0.2111 | 0.2108 |
| outside AF, within 10 beats of a boundary | 0.073 | 0.073 | 0.073 |
| S recall outside AF, DS1 / svdb (difference) | | +0.000 / −0.001 | **−0.014** / +0.000 |
| CORE macro score | 0.7687 | 0.7679 | 0.7668 |

| Rule | B7_side | B7_past |
|---|---|---|
| B1: boundary S calls fall ≥ 0.05 | **fail** | **fail** |
| B3: S recall outside AF | pass | **fail** (DS1 −0.014, limit −0.01) |
| B2, B4, B5, P1, P2, P3 | pass | pass |

B2 passes only as a point estimate (−0.0005 and −0.0008; both intervals include zero). It is not evidence of an
improvement.

**S recall near transitions is `NOT_MEASURABLE`.** CORE holds 16 S beats within 10 beats of an AF boundary.

## 4. Why nothing moved
The idea needs training examples of beats beside an AF boundary, and the training data barely has any:
- CORE has AF in **2 of 100** records: 3,805 AF beats, 49 transitions, 456 AF beats near a boundary, in 235,603 rows.
- The new columns correlate 0.94 with p_af, so for nearly every training beat they repeat what S2 already knows.

A boosted model cannot learn a rule it sees in 0.2 % of rows from two patients. The hypothesis that one-sided context
is *informative* at a boundary is neither confirmed nor refuted; the hypothesis that S2 retrained on CORE can *use* it
is refuted.

## 5. Consequence
- More context features on CORE are not worth another round.
- What is missing is training data with AF **and** beat labels. Adding NH AF rows was tried in round 5 (AF3) and
  failed, partly because NH S labels are unreliable.
- AFDB is rhythm-labelled only. A model trained there would have to treat every beat in AF as N, which is the
  forbidden "AF means N" rule.
