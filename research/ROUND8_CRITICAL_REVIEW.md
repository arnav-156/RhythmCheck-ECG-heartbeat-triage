# Round 8 critical review

Written as a reviewer who wants to reject the findings. Sources: `project_memory/EXPERIMENT_LEDGER_R8.md`, `results/r8/`,
`benchmarks/r8_*.json`, `experiments/INDEPENDENT_TEST_REPORT_R8.md`.

## 1. The questions the round had to answer
| Question | Answer |
|---|---|
| Did a gate detect electrode-off, or merely suppress beats? | G3 detected it for seven of eight failure types and for 99 % of the natural dead stretches, with 0.17 % of clean beats hidden. It did not for low-level electrode-motion residue |
| Were genuine beats near dead stretches suppressed? | Windows are 10 s long, so the first and last seconds next to a failure can be hidden. Such beats stay in the list, flagged. The loss at edges was not measured separately; it is inside the pooled loss figures |
| Was low-voltage ECG mistaken for a disconnected electrode? | Rarely: 0.2 % of 450 windows in two patients. Two patients are weak evidence |
| Does it hold across patients, leads and devices? | Unknown. Development data are Holter recordings. No gate was run on other people, because none passed |
| Are dataset artefacts involved? | Yes, possibly. Seven of nine injected kinds are synthetic and easy. The one built from recorded noise is the one that failed |
| Was Track B powered? | No. 5 S beats near AF boundaries in 1,000 new patients. It was stopped by a count made beforehand |
| Are the denominators right? | Dead-time rates use the injected 3 min minus 1 s at each end. NH `A` labels stay out of false V and are reported apart. "Non-V-label V calls" in the pick rule include them |
| Did the test set influence the pick? | No. The pick was committed (ab7b0f5) before any L8 class was read |
| Did coverage change silently? | No. Valid time, hidden beats and review share are reported for every candidate |
| Is the app the evaluated pipeline? | Yes. L8 was run through `pipeline.analyze`. Beat output equals `main` byte for byte on all demos, also with gaps and flat parts |

## 2. Objections
1. **"G3 nearly works. Ship it."** It hides 4.5 % of real V beats in moderately noisy strips, and it lets 66 % of the V calls
   on electrode residue through. The second is the very failure this round was about. The limits were set beforehand, and both
   misses are clear.
2. **"The D1 limit was made impossible by one injected kind."** Electrode residue is also the only kind made from recorded
   noise, so it is the most realistic one. Removing it after the fact would be choosing the exam after seeing the marks.
3. **"The gate was asked to do two jobs."** This is the best criticism. "No electrode" and "too noisy to read" were
   put in one decision. Hiding a class is right for the first. For the second, real beats are there, and hiding them costs
   recall. Round 4 (P1) and round 5 (N3) had already shown that cost. The protocol should have made the second action a
   flag, not a removal.
4. **"The limits of G1 are odd."** They are. The amplitude limit landed at 0.46 of normal and the recurrence limit at 0.25,
   because each was set alone. White noise has a recurrence of about 0.26, so G1 misses half of it by a hair. Fixing that
   now would be tuning on the failure.
5. **"Order test E0 used a perfect mask."** Yes, so 0.95 is the ceiling, not what a real gate would give.
6. **"Amendments were made late."** A-L8 came after the development outcome was known. It makes no claim easier: it
   withholds a data set and shortens recordings. It does mean the frozen plan was not carried out in full.
7. **"L8 was spent on a model already known to fail."** Partly true. L8-C and L8-V are now consumed for S2. L8-Q, the only set
   with sample-level quality labels, was kept for a round that has a gate to test.

## 3. What went wrong in the process
1. The download script would have kept 10 of 80 subjects. Found by looking at the file count, not by a test.
2. The overlap test was first run without a look at its positive control. The control was built in, and it caught the fault.
3. LONG was postponed for lack of memory and run after the decision was fixed. The first printout of the scorer therefore showed
   criteria as failed that had only not been measured. The final table (`results/r8/selection.json`) has every criterion measured.

## 4. What the round did establish
- S2's beat list in and around dead signal is not usable, and **hiding classes afterwards does not repair it**: dead time also
  spoils the readable part of the same recording (V recall 0.95 → 0.68–0.78, N recall → under 0.05 when 70 % is dead).
  Removing events before feature extraction restores it. This holds for any later gate.
- Amplitude alone is unsafe. Shape recurrence with amplitude separates most dead signal from low-voltage ECG.
- In hand-held recordings labelled normal, S2 names 7.6 % of beats V.
