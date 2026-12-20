# Independent test report, round 8 (L8)

**What this is.** No validity gate passed the development rule, so the deployed model S2 alone was run, once, end to end through
`pipeline.analyze`, on two sets never used in this project. It is a description. No hypothesis of round 8 is confirmed by it.

- Pick frozen: ab7b0f5 (`benchmarks/r8_pick.json`, with model hashes). Checksums: `benchmarks/r8_reservation.json`.
- Raw counts: `results/r8/l8_records/`. Summary: `results/r8/final_l8.json`. Code: `scripts/final_eval_r8.py`.
- Intervals: 95 %, 2,000 resamples of subjects (L8-V) or recordings (L8-C), seed 0.

## L8-V: Long-Term ST DB, first and last hour, 69 subjects, 138 h
Checks before the run: detector sensitivity 0.998 pooled, 97 % of subjects at 0.95 or more, offset within 50 ms in all. Eleven of 80
subjects were excluded for overlap with the European ST-T set (ten declared, one found by us).

| Measure | Value (95 % interval) | Basis |
|---|---|---|
| V recall | **88.0 %** (82.7–94.0) | 5,851 V beats, 46 subjects |
| V beats shown V or flagged | 99.6 % (99.1–99.8) | same |
| S recall | 90.4 % (80.6–96.3) | 4,605 S beats, 51 subjects |
| S beats shown S or flagged | 99.3 % (98.1–99.9) | same |
| V precision, labelled time | 30.3 % (12.9–58.7) | 57 subjects with a V call |
| V calls on normal beats | 39.9 per h (13.4–72.3) | labelled time |
| V calls on no beat | 46.4 per h (12.9–99.3) | labelled time |
| V calls in unlabelled time | 477 per h (109–3,457) | 2.8 h, 8 subjects |
| V calls not on a V label, all recorded time | 95.6 per h (38.1–175.7) | 138 h |
| Events sent to review | 13.7 % (10.2–17.3) | |

- Among the 22 subjects with at least 20 V beats, median V recall is 0.96 and none is below 0.50.
- False V calls are very uneven: the median subject has 1 per hour, and 8 of 69 subjects produce 82 % of them.

## L8-C: CinC 2017, 8,528 hand-held recordings of 9 to 60 s
| Label | Recordings | V calls per h | S calls per h | Review share |
|---|---|---|---|---|
| Normal | 5,076 | **345** (328–363) | 159 (150–167) | 16.4 % |
| AF | 758 | 520 (458–586) | 1,232 (1,181–1,284) | 53.9 % |
| Other rhythm | 2,415 | 530 (496–566) | 348 (329–368) | 29.1 % |
| Noisy | 279 | **3,121** (2,916–3,328) | 683 (587–786) | 76.2 % |

- There are no beat labels. Calls in "normal" recordings are taken as false; in "other rhythm" some may be right.
- In normal recordings 7.6 % of beats are called V and 57 % of the recordings get at least one V call. In one of ten of them
  (508, looked at after the run) the V calls fall on early events (median interval 0.62 of usual) of unusual size, and
  29 % lie in the first or last 1.5 s. That fits touch and motion artefact.
- People are not identified, so the intervals may be too narrow.

## L8-Q: BUT QDB
**Not run, still sealed** (amendment A-L8). It is the only set with sample-level quality classes by experts, and there was no gate to
judge. Electrode-off sensitivity and specificity on independent data are therefore **not measurable** in this round.

## What this shows about the round-8 question
- S2 still names noise as ventricular beats on new people and a new device. Round 8 has no accepted remedy.
- V recall of S2 on 46 new subjects has a lower bound of 82.7 %. Round 7 could not show that with ten patients. This is a
  result for S2, not for this round's candidates.
