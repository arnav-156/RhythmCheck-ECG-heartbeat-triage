# Pipeline Error Analysis (round 4, development data only)

Model analysed: round-3 deployed model **B4** (`models/`, unchanged). Strata:
- NH = Noise Holter DB, 6,130 strips, 309 subject prefixes (ambulatory, 4 devices, expert quality classes);
- LONG = ltdb, 7 records of 14–22 h;
- CORE = DS1 + svdb, dev OOF.

NH and LONG are external to the 100 training patients, so B4 is scored out of sample on them. No locked
benchmark was used. Scripts: `scripts/e0_attrib_r4.py`, `scripts/e12_core_r4.py`, `scripts/devext_r4.py`.
Results: `results/e0_B4.json`, `results/e12_core_B4.json`.

## Two evaluation modes
- **ref**: the classifier on reference beat positions (refined), as in all earlier tables.
- **e2e**: the app's own detector, then the classifier on detected beats. Extra detections count as false
  positives of whatever class they are called.

Every e2e error is attributed to one cause:
- **missed**: a reference beat with no detection within 150 ms;
- **extra**: a detection with no reference beat;
- **context/location**: a matched beat, correct in ref mode but wrong in e2e (the detector changed its RR
  context or fiducial);
- **classifier**: a matched beat, wrong in both modes.

## Data-handling finding (NH)
NH annotations mark QRS onset, not the R peak. The detected R is a median 47 ms later for N beats and 94 ms
later for V beats (up to 178 ms). With the ±50 ms refine used elsewhere, NH V windows were misaligned, and
the first E0 pass showed 980 "missed V" that were matching artefacts.

Fix (NH only, dev): refine in −50…+250 ms around the annotation, and match detections to the refined
positions. A second bug was also fixed before any decision: a boolean AF mask had turned into integers
when the caches were concatenated. All numbers below come from the corrected run.

## Results (B4)
| Stratum | Detector Se / +P | V recall ref → e2e | V ppv ref → e2e | AF false-S (N beats in AF) | decision-ECE (ref) | Review capture / load (e2e) |
|---|---|---|---|---|---|---|
| NH Clean | 99.5 / 96.0 | 0.680 → 0.698 | 0.726 → 0.555 | 0.308 (13,819 beats) | 0.054 | 0.965 / 0.319 |
| NH N1 | 93.2 / 85.6 | 0.796 → 0.747 | 0.088 → 0.040 | 0.140 | 0.073 | 0.945 / 0.483 |
| NH N2 | 79.0 / 73.4 | 0.876 → 0.789 | 0.023 → 0.009 | 0.052 | 0.206 | 0.948 / 0.828 |
| LONG (7 × 14–22 h) | 99.85 / 99.45 | 0.886 → 0.819 | 0.960 → 0.900 | n/a (no rhythm labels) | 0.022 | 0.892 / 0.239 |
| CORE (dev OOF, ref only) | 99.9 / 99.2 (label-free) | 0.929 DS1 / 0.887 svdb | 0.672 / 0.776 | 0.198 (3,805 beats, 2 records) | 0.007 | — |

Sources of false S and false V in e2e mode (counts):

| Stratum | False S: extra / context / classifier | False V: extra / context / classifier |
|---|---|---|
| NH Clean | 1,083 / 1,051 / 9,626 | 970 / 687 / 541 |
| NH N1 | 663 / 1,293 / 1,050 | 4,035 / 1,377 / 2,245 |
| NH N2 | 882 / 527 / 203 | **9,553** / 1,221 / 3,709 (161 true V) |
| LONG | 173 / 2,589 / **53,830** | 1,789 / 2,495 / 1,535 |

## Principal failure mechanisms
1. **Train/serve fiducial mismatch (largest e2e V loss).**
   - The classifier is trained on reference annotations refined ±50 ms, but it serves on the detector's
     fiducial.
   - On CORE, 43 % of V beats (7 % of N) get a detector fiducial more than 20 ms from the training
     fiducial (5th–95th percentile −53…+144 ms).
   - In LONG record 15814 this halves e2e V recall (ref 0.68 → e2e 0.34). Beats off by more than 20 ms have
     e2e V recall 0.19.
   - The same mechanism fits round 3's edb e2e V drop (0.93 → 0.85).
   - A canonical fiducial (`dsp.align_beats`) applied to both annotations and detections cuts the V
     mismatch to 0.1 % on CORE, label-free, with detector Se/+P unchanged. This is experiment **P2**.
2. **AF false S is under-estimated in development.**
   - CORE has AF in only 2 records (3,805 beats) and shows 0.198.
   - NH shows 0.28–0.31 on 13,819 N beats inside AF strips. The ltdb record 14149 (p_af 0.99 throughout,
     no rhythm labels) has 36 % of N beats called S.
   - This matches round 3's ltafdb failure (0.30), so NH reproduces the external failure in development.
3. **p_af measures irregularity, not AF.**
   - On CORE, p_af separates AF beats with AUC 0.92, but only 11.6 % of beats with p_af > 0.9 are AF (svdb
     ectopy and SVT are irregular too).
   - 34 % of CORE S beats (4,446 of 13,142) sit at p_af > 0.5, so hard AF suppression would remove many true S. Hard
     suppression is rejected. p_af is unreliable as an AF-state oracle (relevant to CAL1).
4. **V-dense segments hide V from record-relative features.**
   - NH units 160/161/164 have V recall 0.18–0.45, and their V beats correlate 0.82–0.99 with the
     segment's own median template, because the template is V-like.
   - Misses are called N or F, not S. On CORE, 70 % of missed V are called S (premature and similar to the
     template).
   - This is experiment **V1** (template from non-premature beats).
5. **Noise makes extra detections, and extra detections are called V.**
   - Detector +P falls 96 → 86 → 73 % from Clean to N1 to N2.
   - In N2 strips, 9,553 extra detections are called V against 161 true V, so V ppv is 0.9 %. They are
     flagged for review, so the cost is workload (e2e load 0.83) and false V alarms, not missed beats.
   - This is experiment **P1** (signal-quality routing).
6. **Detector-induced context changes** (extra or missed neighbours alter RR features) cause 4,173 e2e errors
   in NH Clean+N1 and 7,737 in LONG: about 20 % of the e2e errors that are not classifier errors.
7. **Calibration shift:** decision-ECE is 0.054 on NH Clean and 0.206 on N2, against 0.007 on CORE. Noise and
   the ambulatory setting move calibration more than the class prior does.

## Not yet explained
- The S/V/F class mix of the detector's extra detections in clean NH strips: 1,508 called N, 1,083 called S.
- NH S metrics are impossible: the `A` symbol is unreliable (amendment A-NH).
