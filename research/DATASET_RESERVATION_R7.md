# Round 7 benchmark reservation and detector validity (L7)

Protocol: `project_memory/ROUND7_PROTOCOL.md` section 6 (frozen in 6ce02b2). Search and rejected datasets:
`research/DATASET_RESEARCH_R7.md`.

## 1. What is reserved
| Part | Source | Patients | Hours | Rate | Labels | Licence |
|---|---|---|---|---|---|---|
| L7-V | CPSC 2020 training set | 10 | 244.1 | 400 Hz | positions of V and S beats only | none stated by the organisers; used locally, not redistributed |
| L7-N | MIT-BIH Normal Sinus Rhythm DB (nsrdb) | 18 | 437.5 | 128 Hz | every beat (with unlabelled stretches) | ODC-By 1.0 |
| L7-AF | IRIDIA-AF, 60 of 152 patients | 60 | 1,418.1 | 200 Hz | AF episode start and end | CC BY 4.0 |

- IRIDIA-AF selection: lowest record id per patient, `default_rng(7).permutation(patients)[:60]`, first 24-h file.
  A subset was taken because the full archive is 10.5 GB and the server is slow. It was drawn before any file was
  opened.
- None of the three has been used in this project before.

## 2. Order of events (each step is a commit)
| Commit | Step | Seen at that point |
|---|---|---|
| 6ce02b2 | protocol, vocabulary, inclusion, gates, metrics, targets | published record counts of CPSC 2020 |
| cdc2e68 | benchmark script and rule code | nothing from L7 |
| 7329747 | `benchmarks/r7_reservation.json`: 175 file checksums, patients, signal lengths, NaN share | signal headers only |
| 3b33c55 | detector gate, then label counts | label positions and counts; no model output |
| 3436373 | amendments A-N1 and A-N2, evaluation script | gate output; no model output |

**Disclosure.** Published per-record S and V counts of CPSC 2020 were seen in a reader's documentation before the
reservation. They say nothing about model performance, but the set was not chosen blind.

## 3. Detector validity (positions only, no classifier)
| Part | Criterion | Result | |
|---|---|---|---|
| L7-N | G1 pooled sensitivity ≥ 0.99 | 0.9992 | pass |
| | G2 ≥ 90 % of records with sensitivity ≥ 0.95 | 18 of 18 | pass |
| | G4 ≥ 95 % of records with median offset ≤ 50 ms | 18 of 18 (largest 19.4 ms) | pass |
| L7-V | G1v pooled sensitivity over V and S labels ≥ 0.95 | 0.9814 | pass |
| | G4v ≥ 90 % of patients (≥ 20 labels) with median offset ≤ 50 ms | 9 of 9 (largest 2.8 ms) | pass |
| | detector precision | `NOT_MEASURABLE` (normal beats are not labelled) | |
| L7-AF | episode times inside the recording | 100 % | pass |
| | readable patients ≥ 50 | 60 | pass |
| | median rate 30–220 bpm in ≥ 95 % | 100 % | pass |
| | detector sensitivity and precision | `NOT_MEASURABLE` (no beat positions) | |

**Timebase.** Offsets of 0 to −3 ms on CPSC 2020 and −14 to +19 ms on nsrdb, at the native rates above, show that the
labels and signals share one clock (the round-4 VitalDB failure was a timebase error).

**Labels after the gate.** L7-V: 42,516 V and 17,639 S in 10 patients; four patients hold most of them (A04 22,401;
A07 18,633; A10 9,405; A02 4,440) and three have 25 or fewer. L7-N: 1,729,502 N, 93 S, 26 V, 8 F. L7-AF: 89 AF
episodes touch the first day in 50 of 60 patients.

## 4. Limits that follow from the data
- **L7-V** has ten patients, so intervals will be wide whatever the number of beats. A false V there cannot be split
  into "normal beat" and "extra detection".
- **L7-N** can say how often S2 raises a false V in people without significant arrhythmia. It says nothing about V
  recall: 26 V beats in all.
- **L7-AF** has no beat labels. An S call inside AF is counted as false, although a few could be real premature beats.
  Episode boundaries are exact to about one beat.
- **nsrdb gaps (A-N1).** Detector precision is 0.960 because parts of some records carry no labels. Detections there
  are left out of the attributed rate and reported separately.
