# AF research (round 5)

## Mechanism (round-4 audit)
- S is detected mainly from prematurity and RR context (run_short, pre_long, post_pre, pre_q75) plus
  template similarity.
- AF beats are irregular and have a normal QRS, so they satisfy the S signature. p_af is not among
  any class's top-8 split-gain features: the model does not "know" that AF explains the irregularity.
- B4 dev AF false-S: CORE 0.198, NH 0.283.

## A0: why did AF2 (B4 + NH N/V training beats) lose svdb S recall? (dev data only, 2026-12-18)
Fractions of beats that are premature (pre_local < 0.85) or premature with a normal QRS
(premature and tmpl_corr > 0.9):

| Population | n | premature | premature & normal QRS |
|---|---|---|---|
| NH N, strips not in AF (Clean+N1) | 99 346 | 0.058 | **0.031** |
| NH N, AF strips | 16 154 | 0.188 | 0.107 |
| NH `A` (excluded label) | 11 519 | 0.315 | 0.009 |
| CORE N, not in AF | 204 784 | 0.015 | **0.010** |
| CORE N in AF | 3 421 | 0.231 | 0.109 |
| CORE S | 13 142 | 0.643 | 0.373 |

**Two separate effects in NH N:**
- **Non-AF strips:** NH N outside AF is premature with a normal QRS 3× as often as CORE N (0.031 vs
  0.010). This is consistent with sinus arrhythmia or unannotated or mislabelled atrial ectopy in NH.
  These beats teach "premature + normal QRS = N".
- **AF strips:** NH N in AF looks like CORE N in AF (0.107 vs 0.109). These are the beats AF2 was meant
  to add.

**The svdb S beats AF2 lost (452 lost vs 7 919 kept, seed-mean OOF):**
- They are only mildly premature (median pre_local 0.875 vs 0.75 for kept beats).
- They have higher p_af (median 0.64 vs 0.32; share with p_af > 0.5: 0.55 vs 0.40).
- So the lost S beats sit where both effects act: mild prematurity, and an irregular, AF-like context.

**Prediction for AF3 (AF strips only):**
- AF3 removes the non-AF effect, so it should recover part of the S loss.
- Some loss may remain for the mildly premature beats with high p_af, because AF-strip N beats
  legitimately occupy that region. If AF3 still fails C2, AF3b (down-weighted NH) is the pre-registered
  follow-up.

## Experiments
See EXPERIMENT_LEDGER (round 5) and `results/cv_r5.json`.
