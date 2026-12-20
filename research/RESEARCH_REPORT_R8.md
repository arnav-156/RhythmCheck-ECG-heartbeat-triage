# Round 8 research report: signal validity, electrode-off detection and safe gating

**Verdict.** No validity gate passed the rule frozen beforehand. **S2 stays deployed, unchanged.** Dead signal can be found and most of it
removed safely, but the best gate still let realistic electrode noise through, and it hid too many real ventricular beats in
moderately noisy signal. AF transitions were not pursued: the labelled data do not exist in the sources available.

Evidence classes used below: **[D]** development, **[I]** independent external, **[E]** engineering check.

## 1. Why S2 names beats in dead signal [D]
A 3-minute failure was injected into 22 DS1 recordings.
- The beat detector scales its threshold to the last seconds, so it finds "beats" in whatever is left.
- Every signal check in the app is relative to the whole recording or only prints a warning. With electrode noise over the
  whole recording, 22 of 22 records gave no warning and 4,483 V calls per hour.
- A perfectly flat line is handled (no beats). The old warning wrongly said beats "are missing"; its text is corrected.

## 2. Order matters more than expected [D]
With 70 % of a recording dead, S2 also fails in the *readable* 30 %: V recall falls from 0.954 to 0.68–0.78 and N recall to
under 0.05, because the record-wide references are computed from false beats. Hiding classes afterwards repairs none of
this. Removing the events before feature extraction gives 0.950. (A perfect mask was used, so this is a ceiling.)

## 3. Candidates [D]
Limits from section 6 of the protocol. Values for G3 are means of three seeds, scored out of fold.

| Criterion | Limit | G1 dead | G2 rules | G3 learned |
|---|---|---|---|---|
| D1 injected electrode-off, V/h relative to S2 (worst kind) | ≤ 0.10 (≤ 0.20) | **0.67** (0.995) | **0.54** (0.99) | **0.20** (0.66) |
| D2 natural dead time found | ≥ 95 % | **77 %** | **92 %** | 99 % |
| D3 low-voltage ECG wrongly marked | ≤ 5 % | 0.2 % | 0.7 % | 0.2 % |
| D4 genuine beats hidden: CORE / NH Clean / NH N1, worse of N and V | ≤ 0.5 / 1 / 3 % | 0.01 / 0.3 / 2.3 | **0.6 / 9.5 / 5.6** | 0.2 / 0.7 / **4.5** |
| D5 V recall, lower bound, NH Clean + N1 | ≥ −0.02 | −0.009 | **−0.141** | −0.017 |
| D8 patients losing over 0.10 V recall | ≤ 2 | 0 | **9** | 0.3 |
| D9 review share, NH | ≤ +1 point | +0.6 | **+1.9** | **+1.3** |
| V calls not on a V label in NH N2 | ≥ 30 % lower | −17 % | −39 % | −44 % |
| Result | | rejected | rejected | rejected |

D6 and D7 were met by all three. D10 was checked for G3 only for run time (2.1 s for 30 min).

- **What works:** G3 cut V calls to 12 % or less of S2 for every failure type but one. In the natural dead tail of ltdb 14149 they
  fell from 1,584 to 19 per hour.
- **What does not:** "electrode residue" (recorded electrode-motion noise at 40 µV) keeps 66 % of its V calls. It repeats, has
  QRS-like frequencies and passes two detectors.
- **Cost:** in moderately noisy strips (N1) 4.5 % of V beats disappear behind "unreadable".

## 4. AF transitions: not started [D]
The protocol asked for 100 S beats within 10 beats of an AF boundary from 10 patients. In the label files of 1,000 unused Icentia11k
patients there are 3,596 boundaries in 59 patients, but **5** such beats in 2 patients. No experiment was run. Sustained S
was not pursued either, for lack of a new hypothesis.

## 5. Independent evaluation of S2 [I]
Details: `experiments/INDEPENDENT_TEST_REPORT_R8.md`.
- Long-Term ST DB, 69 subjects: V recall 88.0 % (82.7–94.0), S recall 90.4 % (80.6–96.3), 95.6 V calls per hour not on a V label
  (38.1–175.7).
- CinC 2017: 345 V calls per hour in normal hand-held recordings, 3,121 in noisy ones.
- BUT QDB stays sealed, so electrode-off accuracy on independent data is **not measured**.

## 6. Engineering [E]
- Beat tables equal `main` byte for byte on all demos, also with gaps and flat parts; detections are identical on all DS1 records.
- 30 min: 1.5 s. 24 h: peak memory 1.84 → 1.59 GB (an array in the detector is freed earlier).
- Empty and one-sample input gave an exception in `analyze`; it now returns an empty result with a warning.
- New tests cover flat lines, electrode-off, transitions, low voltage, missing samples, severe artefact and short input. Three are strict
  expected failures. Two fix the known defect of S2, one a miss of the rejected gate.
- The gate code stays in the repository as an option that the app does not use.

## 7. Limits
- Dead and low-voltage stretches with natural origin come from 6 recordings, chosen by eye.
- Injected failures are models. Only one is built from recorded noise.
- NH has guided five rounds. Numbers on it are optimistic.
- A long pause of the heart also looks like a flat line. Any later gate must say so; this one's message did.

## 8. Next hypothesis
**Split the two decisions.** "No electrode" may hide a class; "noisy" may only flag. The loss in D4 came from the second
decision, and flagging costs no recall. For electrode residue the open question is whether amplitude *together with* recurrence
separates it from low-voltage ECG, with limits fitted jointly instead of one by one. BUT QDB is untouched and can judge it.

## 9. Literature used
- Orphanidou et al. 2015, signal quality indices for wearable sensors (doi:10.1109/JBHI.2014.2338351): rate plausibility plus template
  correlation; the recurrence measure here follows the same idea.
- Aboukhalil et al. 2008, false arrhythmia alarms (doi:10.1016/j.jbi.2008.03.003).
- Smital et al. 2020, real-time ECG quality assessment (doi:10.1109/TBME.2020.2969719).
(Found through PubMed; abstracts and metadata only, full texts were not read.)
