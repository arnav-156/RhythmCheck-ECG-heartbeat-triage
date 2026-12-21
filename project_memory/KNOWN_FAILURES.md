# Known Failures & Lessons

1. **PhysioNet `wfdb.dl_database` timed out** (manifest fetch). Fixed with own parallel,
   resumable downloader.
2. **Detector v1 (squared energy) missed 14 % of beats in 228**: big PVCs inflate the adaptive
   threshold. Fixed with |derivative| envelope (DS1-selected).
3. **Detector v2 produced P/T-wave FPs inside sinus pauses (232 +P 0.83)** — found on DS2, i.e.
   test-informed. Fix is a standard Pan-Tompkins component; verified no DS1 change
   (Se 0.9990→0.9989, +P 0.9861→0.9862). DS2 +P 0.9871 → 0.9902. Reported transparently.
4. **LightGBM with all features under-detects S (DS1-CV Se 0.32)** while LR reaches 0.56; trees
   latch onto patient-specific cues. Strong regularisation + scale-free features recover S.
5. **Concurrent experiment processes clobbered `cv_results.json`** — rows restored from logs;
   runner now re-reads before writing; run experiments sequentially.
6. **Python `sep=None` CSV sniffing failed on single-column numeric files** — replaced with an
   explicit delimiter check.
7. **DS2 S recall 0.208 (target 0.759) — open.** Record 232: S beats are the dominant rhythm,
   record-relative features invert; DS1 has no such record. Not tuned on DS2. svdb external S
   recall 0.66. See verification/ADVERSARIAL_REVIEW.md F1.
8. **False S alarms in AF (S +P 0.10) — open.** 70 % from 5 AF/flutter records.
9. **No noise warning on heavy noise (v1 app) — fixed** with noise index + flat-run detector.
10. **Results table collapsed inside a hidden Streamlit tab** (st.dataframe width 0) — use st.table.
11. **Impulse spikes** add phantom beats with no warning — open, low.

## Round 8
- **Removed electrode, open.** S2 names beats in what is left of the signal, and the false events also damage the readable part of the
  recording. Three gates rejected. Covered by strict expected-failure tests (`tests/test_round8.py`).
- **Short hand-held recordings, open.** 345 V calls per hour in normal CinC 2017 recordings.
- **Flat-signal warning, fixed.** It said beats in a flat stretch "are missing"; it now says that beats shown there may be artefacts.
- **Empty or one-sample input to `analyze`, fixed.** It raised an exception; the app's input check had hidden this.

## Closure (2026-12-21)
- Every "open" item above is still open at closure; none was worked on in round 9.
- Item 11 (impulse spikes) is partly covered by the spike warning; phantom beats can still appear.
