# Sustained / non-premature S (round 5)

**Problem.**
- High-S (svdb records with sustained atrial rhythms: SVT runs, ectopic atrial rhythm, wandering
  pacemaker, multifocal atrial tachycardia) has B4 S recall 0.348.
- S is detected through prematurity. A beat in a sustained ectopic atrial rhythm is not premature
  relative to its neighbours, so the RR features cannot see it.

**Already tried, not repeated:**
- round-3 GRU over RR sequences (A3: +0.0005, high-S −0.026);
- round-2 P-wave morphology block (no gain);
- round-4 S1 RR-episode change-point features (high-S −0.009, C2 broken).

**Round-5 S2: materially new hypothesis.**
- In a sustained ectopic atrial rhythm the beat is regular, but its P wave differs from the record's
  *sinus* P.
- Round 2's P features described the P region of each beat alone. They did not compare it with a
  reference sinus P of the same record.
- S2 builds that reference: the median detrended P region (−250…−60 ms) of beats with regular timing
  (pre_local ∈ [0.95, 1.05]). Per beat it computes correlation with, and residual from, that template.
- The round-4 ATR block (atrial organisation over 17/65 beats) is added with it, so AF, which has no
  organised P, appears as its own state rather than as "deviant P".

**Known limitation.** If the ectopic rhythm dominates the record, the "regular-timing" template *is*
the ectopic P. The feature then flags the sinus beats instead, which is still a contrast the model can
use, but its direction is not guaranteed.

S2 results are in EXPERIMENT_LEDGER.
