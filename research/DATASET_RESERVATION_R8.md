# Round 8 benchmark reservation (L8)

Written before any file of these sets was downloaded. Only public description pages, file listings and two sample
headers (BUT QDB 100001, LTSTDB s20021) had been read. None of the three sets has been used in this project: BUT QDB was
listed and passed over in round 7 (no beat labels), LTSTDB in rounds 3, 4 and 6 (overlap with the European ST-T set),
CinC 2017 was never considered.

## 1. Reserved parts
| Part | Source | People | Signal | Labels | Licence | Role |
|---|---|---|---|---|---|---|
| **L8-Q** | BUT QDB 1.0.0 | 15 (18 records of 24 h or more) | 1 lead, 1,000 Hz, Bittium Faros 180, free living | quality class 1, 2 or 3, sample by sample, consensus of 3 experts; 3 records in full, 15 in 20-min segments | CC BY 4.0 | can the gate find unusable signal, and does it leave usable signal alone |
| **L8-V** | Long-Term ST DB 1.0.0 (ltstdb) | up to 80, minus overlap | 2 or 3 leads, 250 Hz, Holter | manually corrected beat labels (N, S, V, ...) | ODC-By 1.0 | V recall and suppression of genuine beats in patients |
| **L8-C** | CinC Challenge 2017, public training set | 8,528 short recordings, people not identified | 1 lead, 300 Hz, AliveCor, 9 to 60 s | one label per recording: normal, AF, other, noisy | ODC-By 1.0 | same question as L8-Q on short hand-held recordings, the format the app accepts |

## 2. Selection rules (fixed now)
- **L8-Q:** every record. Consensus columns only. Class 0 ("not annotated") is unlabelled time.
- **L8-V:** the first record of each subject (subject = digits 2 to 4 of the name). Excluded: every record whose header
  says it shares data with the European ST-T DB (edb, consumed in round 3). The database page says there are ten such
  recordings. Their beat-interval sequences are also compared with all edb records, in case a header does not say so; record
  s20021, which is declared as edb e0113, is the positive control of that comparison. From each remaining record: the **first
  4 h and the last 4 h**, each analysed as its own recording. The subset is a matter of download size; the end of a
  recording is included on purpose because that is where electrodes come off. Lead: the app's own rule (MLII, else II,
  else the first).
- **L8-C:** every recording, label file REFERENCE-v3. People are not identified, so each recording counts as one
  unit. If a person contributed several, the intervals are too narrow. This is stated with every result.

## 3. Rejected
| Set | Reason |
|---|---|
| CinC 2011 (12-lead, 10 s, phone quality) | labels refer to all 12 leads together, so single-lead truth is unknown. Used for **development** instead |
| CinC 2015 (ICU alarms) | labels refer to alarms, not to beats or signal quality |
| MIT-BIH Noise Stress Test | already used for development |
| cudb, vfdb, sddb | no beat classes or an incomplete beat audit (rounds 3, 6, 7) |
| every set marked consumed in `project_memory/BENCHMARK_REGISTRY.md` | not independent any more |

## 4. Order
1. This file is committed.
2. Download (`scripts/download_r8.py`); no label file is parsed.
3. `benchmarks/r8_reservation.json`: files, checksums, headers, overlap exclusions.
4. Protocol with hypotheses, candidates, margins and targets is frozen. Development follows.
5. After the pick is committed: label vocabulary and counts, detector check on positions, one run, report.

## 5. What happened (added after the run; the text above is unchanged)
- CinC 2011 was not used, not even for development.
- L8-V: one hour from each end instead of four (amendment A-L8); 69 subjects after overlap exclusion (A-OVL).
- L8-Q was not run and stays sealed (A-L8).
- L8-V and L8-C were run once with S2 only, because no candidate passed.
