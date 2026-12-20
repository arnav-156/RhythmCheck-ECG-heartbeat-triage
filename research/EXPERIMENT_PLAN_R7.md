# Round 7 experiment plan and selection rule (FROZEN before any candidate is trained)

**Baseline B = S2.** Mechanisms: `research/AUDIT_R7.md`. Definitions and statistics:
`project_memory/ROUND7_PROTOCOL.md`.

## Candidates (one variable each)
| ID | Track | Hypothesis | Exact change | Falsified if |
|---|---|---|---|---|
| **A7_flag** | A | S2 has no way to say "this is not a heartbeat", so it calls noise V. Local evidence about the *event* (detector contrast, agreement with a second detector, recurrence of the QRS shape, RR fit) separates noise from V beats better than block noise level (round-4 P1) and without teaching "noisy strip means Q" (round-5 N3) | Event validator (below). A V call with validity < θ_A becomes **Q, "possible noise artefact"**. It stays flagged for review and its reason names the original V call. S2 is unchanged | NH false V/h falls by less than 20 %, or V recall breaks A3–A5 |
| **D7_gate** | A | Extra detections also corrupt the RR and template features of their neighbours, so removing them *before* features repairs true beats too | Same validator. Events with validity < θ_D are removed before feature extraction (counted and listed). S2 is unchanged | as A7_flag, or missed detections break A6 |
| **B7_side** | B | p_af is computed in windows centred on the beat (21–65 beats). Next to a boundary half the window is the other rhythm, p_af drops, and irregular beats look premature. Context from one side only stays valid on that side | Two LightGBM inputs: mean p_af of the next 20 beats and of the previous 20 beats (self excluded; shorter at the edges; own p_af if a side is empty). CORE retrained as S2. **Non-causal**, like S2 itself: the app analyses finished recordings | AFDB S calls inside AF within 10 beats of a boundary fall by less than 0.05 |
| **B7_past** | B | Same, with the past side only (causal form) | Only the previous-20-beats column | same; it should help at AF offset and not at onset |

**Event validator.** LightGBM binary model (200 trees, 15 leaves, learning rate 0.05, min_child_samples 200,
subsample and colsample 0.8). Inputs: the 14 `events.EVENT_NAMES` plus 4 existing template features (tmpl_corr,
tmpl_qrs_corr, ptp_ratio, width_ratio). Rows: every detector event of CORE (100 patients), clean and with nstdb
`em`/`ma` noise at 12, 6, 0 and −6 dB. Target: matched to a reference beat or not. Weights: extras total 1; matched
N, S and V total 1/3 each, so abnormal beats are not sacrificed. Folds and seeds as S2.

**Thresholds** come from CORE out-of-fold validity only; NH and LONG are never used to set them.
- θ_A = the 1 % quantile for matched V events, all noise levels pooled.
- θ_D = the smallest, over N, S and V, of the 0.25 % quantile for matched events.

No other value is tried. The whole trade-off curve on NH may be drawn afterwards, as description only.

**Not repeated:** block noise routing (P1), noise as class Q in training (N3), noise augmentation of S2 (C6),
detector positions (P2, P3, D6), hard AF gate, NH rows for AF (AF3), RR dispersion (A6).

**Track C (sustained S).** The audit produced no new testable hypothesis: PDEV, its slow-reference variant and
noise-free P templates were tested in rounds 5 and 6. No experiment. The limitation stays documented.

## Data
| Set | Role |
|---|---|
| CORE (DS1 + svdb) | training, out-of-fold evaluation, thresholds |
| NH (Noise Holter DB, 309 subjects) | real-noise evaluation per quality stratum. Never trained on |
| LONG (ltdb, 7 records, 147 h) | long-record evaluation. Never trained on |
| AFDB (23 records with signals) | AF-boundary evaluation. Its RR data trained the AF model, so p_af comes from record-grouped refits |

## Component rules
**Track A** (A7_flag, D7_gate), all required:
- **A1.** NH pooled false V/h: relative fall ≥ 20 %, and the 97.5 % upper bound of the paired difference < 0.
- **A2.** LONG false V/h ≤ B.
- **A3.** V recall on NH pooled: 95 % lower bound of the paired difference ≥ −0.02. LONG: point difference ≥ −0.01.
- **A4.** V recall in each NH stratum (clean, N1, N2): point difference ≥ −0.02.
- **A5.** Review capture: share of reference V beats whose matched event is flagged for review ≥ B − 0.005 (NH, LONG).
- **A6.** Missed detections: detector sensitivity for N and V ≥ B − 0.002 on LONG and ≥ B − 0.005 on NH clean.
- **A7.** Synthetic noise: ≥ 0.97 of matched V events kept at each of clean, 12, 6 and 0 dB (CORE out-of-fold).
- **A8.** V precision on NH pooled and on LONG ≥ B.

**Track B** (B7_side, B7_past), all required:
- **B1.** AFDB S calls inside AF within 10 beats of a boundary: fall ≥ 0.05, 97.5 % upper bound of the paired
  record-bootstrap difference < 0.
- **B2.** AF false-S over *all* AF beats must also fall: AFDB < B and NH < B (point estimates); CORE ≤ B + 0.02. Near-boundary
  beats are about 1 % of AF beats in AFDB, so B1 alone would not show the reduction the directive asks for.
- **B3.** S recall outside AF on CORE: 95 % lower bound of the paired patient difference ≥ −0.03 **and** point
  difference ≥ −0.01 on DS1 and on svdb.
- **B4.** Round-6 constraints without the vacuous term: V recall ≥ B − 0.01 and V precision ≥ B − 0.03 (DS1, svdb);
  S precision ≥ B − 0.02; F recall ≥ B − 0.02 and within-208 F ≥ 0.85; patients with V recall < 0.5 ≤ B + 1.
- **B5.** High-S S recall ≥ B − 0.02.

**Both tracks:**
- **P1.** Review workload at the deployed τ: flagged share ≤ B + 0.01 on NH and LONG.
- **P2.** Calibration: decision-ECE ≤ B + 0.005 on NH and LONG and ≤ 0.03 on CORE.
- **P3.** Patient consistency: at most 3 patients (≥ 20 beats of the class) lose more than 0.10 recall, for S and
  for V.
- **P4.** 30-min latency ≤ 10 s; 24-h peak RAM ≤ 2 GB.

## Final pick
The directive requires a replacement for S2 to reduce **both** false V alarms and AF false-S. Therefore:
1. Each track keeps its passing candidate with the larger primary reduction.
2. If both tracks have one, the two are combined and run once. The combination must pass **all** rules of both
   tracks. If it does, it is the pick.
3. Otherwise **S2 stays deployed**. A candidate that passed only its own track is reported as a development-only
   finding and is not deployed.

**Margin reasons.**
- 0.01–0.02 for V recall: S2's own seed SD is 0.009–0.011.
- −0.03 for the S-recall bound: seed SD 0.008 on svdb and 0.089 on DS1.
- 0.05 for B1: about a third of the excess near boundaries over stable AF found in the audit.
- 20 % for A1: smaller changes would not alter a reviewer's work.
- P3: the round-6 margin, kept.

**Budget.** At most 2 h CPU per candidate. No hyper-parameter search. Each candidate runs once.
