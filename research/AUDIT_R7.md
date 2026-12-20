# Round 7 audit (completed before any experiment)

Development data only: NH (Noise Holter DB), LONG (ltdb), CORE (DS1 + svdb), AFDB. Reproduce with
`python -m scripts.events_r7 nh|long|core`, `python -m scripts.afdb_r7` and
`python -m scripts.audit_r7 s2cache|noise|aftrans|afdb|baseline`. Numbers: `results/r7/audit_*.json`,
`results/r7/baseline_s2.json`.

## 1. Repository state
- `main` = `origin/main` = `44236f3`. The directive assumed round 6 was unmerged; the owner had already asked for the
  merge, so `main` contains round 6 and one release-status commit. `round7` starts there. Tree clean at the start.
- Tests on `round7` before any change to serving code: 72 passed, 1 skipped (67 + 5 new evaluation tests).
- S2 artifact hashes, identical to round 6:

| File | SHA-256 |
|---|---|
| models/lgbm.txt | `016ad3ee2940d1221d1dcdfd3eef60c9e896b1e6da669ca6ae0feb6217637359` |
| models/predictor.json | `dc8d48174ea256777bb4bb80c7719b7712c4e4b1b7ff27e045b528ae37fffd97` |
| models/cnn.npz | `64e403aba8a019b011b2a2ba120331fd7141f4bc3dd6316ae2917be287875885` |
| models/af_lgbm.txt | `58fa5ecf13f4c83c6133c2c053c1a5f6f6b523090967903ed22e1de97531c21f` |

## 2. Pipeline, and where each error starts
| Stage | Code | Errors that start here |
|---|---|---|
| Input checks | `io._validate` | more than 5 % missing is rejected; otherwise gaps are interpolated and adjacent beats flagged |
| Preprocessing | `dsp.preprocess` (360 Hz, 0.5–40 Hz zero-phase) | in-band noise survives; the filter needs the whole recording (non-causal) |
| Detection | `dsp.detect_beats` (slope envelope, local threshold, search-back) | **extra detections in noise**; missed wide V beats. The threshold adapts to the local level, so in a noisy stretch it follows the noise |
| Fiducial | `dsp.refine_peaks` (±50 ms) | shifted windows on wide or noisy QRS (round-6 attribution) |
| Features | `features.extract` | an extra detection splits the RR interval and changes the premature-beat features of its neighbours; templates mix noise and beats |
| AF context | `af_lgbm` on RR only, windows of 21–65 beats centred on the beat | **p_af blends two rhythms near a boundary** |
| Classification | LightGBM + CNN, mean, argmax | must give every event a heartbeat class; "not a heartbeat" does not exist |
| Calibration | vector scaling | changes shown confidence only, not the decision |
| Review | class ≠ N, confidence < 0.95, or gap | every V call is flagged, so false V becomes review work |
| App | `app.py` | noise appears as a segment warning, never per event |

**Training and serving differ in one way:** training uses annotated positions, serving uses detections. Extra
detections are never seen in training.

## 3. Noise: where false V comes from
S2 under the Round-7 definitions (patient-bootstrap 95 % intervals):

| Set | Hours | V recall | V precision | False V/h | on N beats/h | on extras/h |
|---|---|---|---|---|---|---|
| NH clean | 20.2 | 0.695 (0.551–0.855) | 0.541 | 115 (68–172) | 69 | 45 |
| NH N1 (moderate) | 7.5 | 0.749 (0.665–0.808) | 0.040 | 1,033 (867–1,212) | 502 | 531 |
| NH N2 (heavy) | 7.2 | 0.807 (0.726–0.873) | 0.009 | 1,994 (1,739–2,277) | 683 | 1,311 |
| LONG | 146.8 | 0.830 (0.623–0.952) | 0.875 | 52 (9–102) | 38 | 12 |

- **Extras are about half of the false V in moderate noise and two thirds in heavy noise.** The rest are real N beats
  whose waveform noise has distorted.
- NH strips were chosen for noise, so these hourly rates are not a forecast for ordinary recordings.
- NH `A` positions drew 22,686 more V calls (clean 9, N1 4,264, N2 18,413). Their labels are not valid, so they are
  counted and not judged.
- **Shape of the extras.** In N1 and N2, 89–91 % lie 0.15–0.45 s from a reference beat: they sit *between* true beats and
  split the RR interval. Most are isolated (12–23 % follow another extra). In LONG, 70 % have no reference beat within
  1 s and 71 % follow another extra: these are bursts.
- **What separates noise V calls from true V calls** (AUC, 0.5 = none; below 0.5 the true beat has the higher value):

| Feature | NH clean | N1 | N2 | LONG |
|---|---|---|---|---|
| detector contrast against ±1.5 s | 0.07 | 0.07 | 0.08 | 0.06 |
| envelope level next to the event | 0.88 | 0.94 | 0.92 | 0.88 |
| number of nearby envelope peaks | 0.85 | 0.90 | 0.86 | 0.92 |
| low-frequency content / QRS amplitude | 0.83 | 0.90 | 0.87 | 0.86 |
| second-detector agreement | 0.12 | 0.25 | 0.32 | 0.44 |
| QRS shape recurrence | 0.31 | 0.44 | 0.50 | 0.15 |

  Detector contrast separates the two in every stratum, **including within noisy strips**. Round-4 P1 used block noise
  level, which cannot tell a true V beat from noise in the same block. The model receives none of these features.
- **Synthetic noise on CORE** (nstdb added): extras rise from 2,234 (clean) to 38,534 (6 dB) and 153,039 (−6 dB), while V
  sensitivity falls only from 0.969 to 0.961 and 0.886. The detector errs towards extra events.
- **Side finding:** in clean CORE the detector misses 3.1 % of V beats but only 0.1 % of N beats.

## 4. AF transitions
S2 on AFDB: 23 records, 281 AF episodes, p_af from record-grouped refits.

| AF beats | Beats | Called S | mean p_af | p_af < 0.5 |
|---|---|---|---|---|
| 0–5 after onset | 1,399 | 0.382 | 0.61 | 39 % |
| 5–10 after onset | 1,358 | 0.310 | 0.71 | 25 % |
| 10–20 after onset | 2,560 | 0.290 | 0.81 | 13 % |
| 0–5 before the end | 1,374 | 0.369 | 0.62 | 37 % |
| 5–10 before the end | 1,333 | 0.320 | 0.71 | 24 % |
| at least 80 from any boundary | 516,407 | 0.209 | 0.88 | 10 % |
| in episodes shorter than 30 beats | 484 | 0.612 | 0.49 | 53 % |
| in episodes of 30–100 beats | 3,574 | 0.306 | 0.79 | 15 % |

- **The AF score lags at both edges, symmetrically.** That is what a centred window predicts. Where p_af is low, AF beats
  look premature and are called S. Very short episodes are the worst case.
- On the non-AF side, p_af is raised (0.44) and 6–9 % of beats are called S, against 5 % in stable non-AF. AFDB has no
  beat types, so it is unknown how many of these are real.
- **Scale matters:** beats within 10 of a boundary are 1 % of AF beats in AFDB and about 2 % of its S calls inside AF. The
  larger problem is still the 21 % in *stable* AF, where p_af is already high. A transition fix cannot remove that.
- NH has only 22 strips with mixed rhythm (164 AF beats near a boundary): too few to use.
- **S recall near a transition is not measurable.** DS1 has 10 S beats within 10 beats of a boundary and 16 inside AF.

## 5. Quality indicators in the code
`noise_index` and `beat_noise` (block noise level), `flat_fraction`, `impulse_rate`, `tmpl_corr`. They drive warnings
only. None describes a single event relative to its surroundings.

## 6. Patient-level data
CORE 100 patients; NH 309 subjects (130 with V in clean strips, 49 in N1, 27 in N2); LONG 7 records; AFDB 23 records.
The limits are LONG for V and the 27 N2 subjects with V.

## 7. Resources
30-min latency 1.27 s and 24-h peak memory 1.84 GB (round 6), so at most 0.16 GB is free. Any new per-beat signal
analysis must run in chunks. Free memory on this machine was 5–8 GB during the audit.

## 8. Already rejected, not to be repeated
P1 block-noise routing (V recall in N1 0.78 to 0.70); N3 noise as class Q (V recall 0.70 to 0.57); C6 noise augmentation;
P2, P3, D6 fiducial changes; AF2, AF3, AF3b NH rows; hard AF gate (lost 11 % of real S); CAL1; A6 RR dispersion; B6 slow P
reference.

## 9. Problems found in earlier evaluation code
- NH S precision was 0 by construction (no valid S labels) and sat inside a frozen rule.
- `experiments_r4._nsv` and `noise_strata` return 0 for an empty denominator (`max(1, n)`). Historical results are left as
  they are; Round 7 uses `evalr7.rate`, which returns `NOT_MEASURABLE`.
- Round-6 "classifier" false V included V calls on NH `A` positions (18,413 of 21,960 in N2). The Round-7 split
  separates them.

## 10. Hypotheses, in order
1. **Event validity** (Track A): evidence about the event itself can remove noise V while keeping true V in noise.
2. **Removing extras before features** also repairs their neighbours.
3. **One-sided AF context** (Track B) keeps p_af valid at a boundary. Expected effect: clear near boundaries, small
   overall.
4. Sustained S: no new testable idea. Left as a documented limitation.
5. For a later round: the 3 % of V beats the detector misses.
