# Architecture Selection Report

## Rule (frozen before CNN results; planning/DECISION_LOG.md)
Maximise BMR = (S recall + V recall)/2 on DS1 patient-grouped 5-fold CV (pooled OOF, mean over
seeds) subject to S precision ≥ 0.20 and V precision ≥ 0.50. Ties (< 0.02 BMR) → macro-F1(N,S,V),
then deployability.

## Evidence (DS1 grouped CV; ± = std over seeds; full table results/cv_results.json)
| Config | S Se | S +P | V Se | V +P | macro-F1 | BMR | constraints |
|---|---|---|---|---|---|---|---|
| B0 all-normal | 0 | – | 0 | – | 0.316 | 0 | ✗ |
| B1 LR, RR only | 0.338 | 0.091 | 0.448 | 0.575 | 0.499 | 0.393 | ✗ |
| B2 LR, RR + morphology (de Chazal-style) | 0.463 | 0.116 | 0.473 | 0.378 | 0.493 | 0.468 | ✗ |
| A LR, + record-normalised | 0.560 | 0.120 | 0.539 | 0.591 | 0.557 | 0.549 | ✗ |
| B LGBM, all features | 0.316 | 0.250 | 0.908 | 0.787 | 0.697 | 0.612 | ✓ |
| B LGBM, scale-free + irreg, strong reg | 0.582 ± 0.057 | 0.240 | 0.861 ± 0.045 | 0.725 | 0.692 | 0.722 | ✓ |
| C hybrid CNN (RR + record-normalised side input) | 0.680 ± 0.010 | 0.189 | 0.808 ± 0.048 | 0.775 | 0.668 | 0.744 | ✗ (S +P) |
| C CNN without record-normalised side input (ablation) | 0.553 | 0.129 | 0.703 | 0.636 | 0.580 | 0.628 | ✗ |
| **E ensemble: CNN + LGBM(scale-free, irreg, reg)** | **0.635** | **0.229** | **0.838** | **0.775** | **0.696** | **0.737** | ✓ |

**Selected: E (probability average of the hybrid CNN and the regularised LightGBM).**
It is the best constraint-satisfying model; vs. LGBM alone the BMR gap (0.015) is inside the tie
band and macro-F1 breaks the tie (0.696 vs 0.692) — a narrow margin; LGBM alone is a near-equal,
simpler fallback. Serving cost is small: the CNN runs as a numpy forward pass (no torch).

## Why the others were rejected
- Linear models (A, B1, B2): S precision 0.09–0.12 → would flood reviewers; V recall ≤ 0.54.
- CNN alone: highest BMR but violates S precision ≥ 0.20 (0.189).
- LGBM with all features: trees latch onto absolute, patient-specific cues; S recall 0.32.

## Ablations that informed the design
| Change | Effect (DS1 CV) |
|---|---|
| + record-normalised features, LR | S 0.46→0.56, V 0.47→0.54 |
| + record-normalised features, LGBM | V 0.82→0.91, S 0.21→0.32 |
| − record-normalised side input, CNN | BMR 0.744→0.628 |
| class weights none / sqrt / balanced (LGBM) | S 0.22 / 0.24 / 0.32 |
| strong regularisation + scale-free features (LGBM) | S 0.32→0.58, V +P 0.79→0.73 |
| + RR-irregularity feature | S +0.03 (within seed noise) |
| temperature scaling | LGBM ECE 0.038→0.006; LR 0.077→0.120 (worse: does not transfer across patients) |

## Remaining weaknesses (confirmed later on DS2 — see verification/)
S-dominant rhythms (record 232) and AF records break the "premature relative to the patient's
own rhythm" assumption that drives S detection; DS1 contains no record with > 13 % S beats, so
grouped CV on DS1 could not expose this. F and Q remain unreliable (tiny support).
