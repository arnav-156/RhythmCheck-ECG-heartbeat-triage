# Noise analysis (round 5, development data only)

**Data.** NH = Noise Holter DB, expert strip classes Clean / N1 / N2.
**Pipeline.** End to end: app detector → B4. Every detection counts; unmatched detections are "extras".
**Source.** `experiments_r5.noise_strata`, B4 from the round-4 E0 predictions.

| Stratum | V recall | V ppv | extras called V | extras called S | Q calls | flagged |
|---|---|---|---|---|---|---|
| Clean | 0.707 | 0.554 | 970 | 1 083 | 259 | 0.095 |
| N1 | 0.776 | **0.026** | 4 035 | 663 | 575 | 0.088 |
| N2 | 0.825 | **0.004** | 9 553 | 882 | 1 013 | 0.195 |
| All | 0.718 | 0.063 | 14 558 | 2 628 | 1 847 | 0.378 |

**Findings.**
- **In noisy strips, a V call is almost always wrong.** Noise detections the detector produces are
  classified V (wide, odd morphology) rather than Q.
- **The classifier has almost no "noise" training class.** CORE Q is tiny (paced and unclassifiable
  beats), so a noise artefact has nowhere to go except V.
- **Round-4 P1 was rejected.** It re-routed beats with high noise to "unreadable" by threshold, and cut
  V recall (N1 0.78 → 0.70) for little precision gain.
- **Round-5 N3 hypothesis:** teach the classifier what noise detections look like. NH N1/N2 extras are
  added as class Q, out of fold by NH subject, so noise is flagged as "unreadable" (Q, which goes to
  review) instead of V.
  - This keeps the app's behaviour "do not silently discard": a Q call is shown and flagged.
  - The quality index stays a strip-level warning in the app (unchanged).

N3 results are in EXPERIMENT_LEDGER.
