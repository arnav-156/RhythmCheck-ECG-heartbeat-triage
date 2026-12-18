# Fiducial analysis (round 5, development data only)

**Conventions compared.**
- Training uses the reference annotation sample, refined by `dsp.refine_peaks`. This is what B4 was
  trained on.
- Serving uses `dsp.detect_beats`, the app's QRS detector, which is all an uploaded file has.

**Scope.** CORE (DS1 + svdb), app preprocessing, matching tolerance 150 ms, 2026-12-18.

## Detector position minus refined reference position
| Class | Beats | Median signed shift | Median abs shift | p90 abs shift | Share shifted > 20 ms | Unmatched |
|---|---|---|---|---|---|---|
| N | 208 032 | 0.0 ms | 0.0 ms | 0.0 ms | 0.071 | 0.0008 |
| S | 13 120 | 0.0 ms | 0.0 ms | 0.0 ms | 0.079 | 0.0017 |
| **V** | 13 305 | 0.0 ms | 8.3 ms | **138.9 ms** | **0.428** | **0.031** |
| F | 437 | 0.0 ms | 0.0 ms | 22.2 ms | 0.124 | 0.0023 |

Mean detector match per record: 0.998 (no record below 0.98).

**Findings.**
- **Bimodal V shift.** The detector either agrees exactly or jumps to another lobe of the wide QRS (or
  to the T wave), more than 100 ms away. A served V window is therefore often displaced by a large
  fraction of the QRS width relative to training.
- **The shift is systematic per record, not random.** Of the 49 records with ≥ 50 V beats, 8 have
  < 10 % of V beats shifted; others have ≥ 95 % shifted (803, 872, 851, 201, 208). Patient-level V
  failures in the e2e mode follow from this.
- **N and S are mostly unaffected** (93 % unshifted). The 7 % shifted N beats are mainly noisy or
  low-amplitude segments.

**Consequences.**
- Round-4 P2 (re-defining the fiducial as the envelope maximum for both training and serving) was a
  *different* fiducial for everyone and cost V precision.
- Round-5 **P3** keeps the detector exactly as served and trains on the detector's own positions
  (`scripts/core_r5.py`; matched beats take the detector position, unmatched beats keep the
  reference). Train/serve parity holds by construction for 99.8 % of beats.
- Acceptance is pre-registered as rule 7: e2e V recall up, e2e V ppv not down.
- **Fiducial uncertainty as an input (directive option): not implemented.** The served pipeline has no
  second fiducial to measure disagreement against. A detector-vs-template-peak disagreement feature
  could be built, but P3 tests the simpler hypothesis first, and its outcome decides whether this is
  worth doing.
