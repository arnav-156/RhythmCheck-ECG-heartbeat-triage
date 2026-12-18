# End-to-end attribution (round 5, development data only)

**Modes.**
- **ref:** classifier on the reference beat positions, i.e. classifier error alone.
- **e2e:** app detector → classifier. Unmatched detections ("extras") count as false calls.

**Data.** NH = Noise Holter Clean + N1 (S excluded, `A` unreliable). LONG = ltdb.

| Model | NH V recall ref → e2e | NH V ppv ref → e2e | LONG V recall ref → e2e | LONG V ppv ref → e2e | LONG S recall ref → e2e |
|---|---|---|---|---|---|
| B4 (deployed) | 0.693 → 0.703 | 0.394 → **0.236** | 0.888 → **0.820** | 0.960 → 0.885 | 0.802 → 0.778 |
| AF3 | 0.690 → 0.690 | 0.502 → 0.282 | 0.894 → 0.826 | 0.965 → 0.868 | 0.752 → 0.728 |
| AF3b | 0.687 → 0.683 | 0.534 → 0.300 | 0.892 → 0.825 | 0.966 → 0.869 | 0.745 → 0.723 |
| P3 (detector fiducial) | 0.714 → 0.727 | 0.365 → 0.226 | 0.895 → **0.844** | 0.955 → **0.783** | 0.786 → 0.735 |
| N3 (noise → Q) | 0.597 → 0.569 | 0.648 → **0.539** | 0.886 → 0.828 | 0.961 → 0.888 | 0.807 → 0.788 |

**Attribution for B4.**
- **NH V precision (0.394 → 0.236) is lost in the pipeline,** through noise detections called V.
  Per stratum (NOISE_ANALYSIS.md): Clean V ppv 0.55, N1 0.03, N2 0.004.
- **LONG V recall (0.888 → 0.820) is lost in the pipeline,** through the fiducial mismatch on wide
  beats (FIDUCIAL_ANALYSIS.md: 43 % of V beats shifted > 20 ms).
- **S is mostly a classifier problem.** The gap between modes is small (0.80 → 0.78 on LONG); the
  limits are the reference-mode S recall and the AF confusion.

**What each candidate moved.**
- **P3** closes the LONG V recall gap partly (+0.024 e2e), as designed, but opens a larger V precision
  gap (0.885 → 0.783).
- **N3** closes the NH precision gap (0.236 → 0.539), as designed, but loses recall in every mode.
- **AF3 / AF3b** improve precision in both modes and leave the pipeline gaps unchanged.

**No candidate improved the complete application without a larger regression elsewhere.** Per the
directive, "do not claim classifier improvement when the complete application becomes worse", none is
claimed.
