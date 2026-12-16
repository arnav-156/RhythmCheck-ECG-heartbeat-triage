# Next Actions (priority order)
1. **Author:** deploy (BLOCKERS.md), add the URL to the README, check cold start on a phone, edit the AI disclosure.
2. **Reserve a new benchmark first** (e.g. European ST-T DB or LTAFDB subset) before any round-3 work.
3. **Calibration regression:** fit the temperature per source or on DS1-like data only; evaluate
   class-wise ECE. Must be decided on dev data only.
4. **Sustained / non-premature S rhythms:** P-wave delineation (presence, PR interval, P morphology vs
   the dominant P) or rhythm-onset modelling (sequence model over ±50 beats). Dev target: svdb 865/822.
5. **Aberrant S beats called V** (svdb 861): QRS-width-independent atrial cues.
6. **AF vs frequent ectopy:** atrial-activity features (f-wave energy in TQ segments) on top of RR.
7. **F-class regression** (DS2 44 → 17 %): include F recall in the selection constraints.
