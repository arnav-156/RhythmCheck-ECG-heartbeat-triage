# Round-3 Independent Test Report (locked benchmarks L1 and L2)

## Procedure
- **Reservation:** the benchmarks were reserved before any round-3 experiment (`e9e8f70`). Their aggregate manifests and eligibility were committed in `9cff1f8`.
- **Freeze:** the final model was frozen and committed in `478d5cc` before either benchmark was run.
- **Run:** each benchmark is evaluated once with `python -m scripts.final_eval_r3 <bench>`. Nothing was refit, re-thresholded or re-chosen afterwards.
- **Post-hoc reporting:** `python -m scripts.paired_r3 <bench>` only re-reads the saved predictions.
- **First L1 attempt:** it crashed before the first record was loaded, because `data/edb/RECORDS` had not been downloaded. No prediction or metric was produced. The script now reads the reserved record list from `benchmarks/r3_manifest.json`, and the run was then started once.
- **Compared on the same reference beats:**
  - round 3 (frozen);
  - round 2 (archived `models/round2/`);
  - round 1;
  - B2r (linear, RR + morphology, fit on the same 100 development patients);
  - B0 (all normal).
- **Confidence intervals:** 95 % CIs resample subjects. edb records of one person stay together: 90 records, 79 subjects.

## L1 — European ST-T database (edb): 90 records, 79 subjects, 250 Hz, cardiologist labels
**Raw outputs:**
- `results/final_r3_edb.json`;
- `results/final_r3_edb_paired.json`;
- `results/final_r3_edb.log`;
- `results/figures/r3_edb_reliability.png`.

**Lead shift.** No record has an MLII lead. The leads used, per the app's rule (MLII → II → channel 0), were:
V5 39, MLIII 18, V4 15, V2 9, V1 4, V3 4, D3 1. The model was trained on MLII (MIT-BIH) and svdb's ECG lead only.
This benchmark therefore tests new patients **and** new lead placements at once.

**Class counts:**
- N 784,633; S 1,095; V 4,467; F 354; Q 11.
- Excluded, non-beat or unmapped annotation symbols: `s` 1,100, `~` 8,918, `T` 1,361, `"` 122, `|` 78, `n` 5.

### Reference beat positions

| Model | S recall [95 % CI] | S ppv [CI] | V recall [CI] | V ppv | F recall | macro-F1 N,S,V [CI] | decision ECE | Brier | log loss | τ | capture S+V+F | review |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **round 3** | **0.800** [0.709, 0.921] | **0.087** [0.035, 0.172] | 0.930 [0.853, 0.974] | **0.567** | 0.189 | **0.617** [0.540, 0.676] | **0.016** | **0.007** | **0.026** | 0.94 | **0.988** | 7.1 % |
| round 2 | 0.767 [0.652, 0.918] | 0.065 [0.024, 0.155] | **0.950** [0.906, 0.976] | 0.534 | 0.198 | 0.597 [0.519, 0.665] | 0.056 | 0.051 | 0.116 | 0.68 | 0.979 | 7.6 % |
| round 1 | 0.753 [0.636, 0.903] | 0.027 | 0.854 [0.739, 0.948] | 0.303 | 0.201 | 0.489 [0.419, 0.552] | 0.066 | 0.109 | 0.223 | — | 0.980 | 6.9 % |
| B2r | 0.730 | 0.022 | 0.452 | 0.152 | 0.099 | 0.400 | 0.106 | 0.231 | 0.514 | 0.5 | 0.950 | 19.1 % |
| B0 (all N) | 0 | — | 0 | — | 0 | 0.332 | — | — | — | — | — | — |

**Paired round 3 − round 2 (subject bootstrap):**
- S recall +0.031 [0.000, +0.059].
- V recall −0.019 [−0.054, +0.001].
- Neither difference is clearly outside zero.

**Error counts (round 3 vs round 2):**
- False S 9,240 vs 12,139 (−24 %).
- False V 3,177 vs 3,696.
- S→V 141 vs 158.
- V→S 151 vs 120.

**Spread across subjects:**
- 31 subjects have ≥ 5 S beats: median S recall 0.92, 2 below 50 %.
- 34 subjects have ≥ 5 V beats: median V recall 0.95, 2 below 50 %.

**AF:** one record (2,774 AF beats). The AF false-S rate is 0.278 vs 0.529 for round 2, but it rests on a single patient.

**End-to-end with the app's own beat detector (round 3):**
- Detector sensitivity 0.998, ppv 0.969: about 3 % extra detections, presumably mostly noise.
- S 0.731 / 0.044, V 0.851 / 0.289, macro-F1 0.499.
- The extra detections become false V and false S calls. End-to-end performance on these leads is clearly below performance on reference beats.

**The top-6 records by false S calls hold 44 % of them:** e0409 1,212; e0211 873; e0136 751; e0606 417; e0405 416; e0801 412.

### Round-1 success targets on L1 (reference beats)

| Target | round 3 | Met? |
|---|---|---|
| S recall ≥ 75.9 % | 80.0 % (CI lower bound 70.9 %) | yes on the point estimate; not established statistically |
| Review capture of S+V+F ≥ 90 % | 98.8 % at 7.1 % review | yes |
| V recall ≥ 77.7 % | 93.0 % (CI lower bound 85.3 %) | yes |

### What L1 shows
1. **The calibration fix transfers.**
   - On 79 unseen subjects and unseen leads, decision ECE falls from 0.056 (round 2) to 0.016.
   - Brier falls from 0.051 to 0.007; log loss from 0.116 to 0.026.
   - This is the clearest round-3 gain and was predicted by D5 on development data.
2. **S detection generalises in recall but not in precision.**
   - S recall is 0.80, but S ppv is 0.087: about 10.5 false S alarms per true S beat.
   - S beats are 0.14 % of edb beats, so even a 1.2 % false-S rate on N beats swamps them.
   - Round 3 cuts false S by 24 % against round 2. That is real, but the S ppv is still not usable on its own.
3. **V holds** with no MLII lead (0.93 recall), with a non-significant drop against round 2.
4. **F does not generalise:** 0.19 recall for every model. This matches the development finding that F cannot be learned across patients from these data.
5. **The detector** adds false beats on these leads. End-to-end numbers are what an app user would see.

## L2 — Long-Term AF database (ltafdb): 84 records (treated as subjects), about 24 h each, 128 Hz
**Raw outputs:**
- `results/final_r3_ltafdb.json`;
- `results/final_r3_ltafdb_paired.json`;
- `results/figures/r3_ltafdb_reliability.png`.

**The run:** 2 workers, 2.5 h. Lead: channel 0 (`ECG`) for all 84 records.

**Class counts:**
- N 8,710,873; S 152,332; V 132,679; F 0; Q 89.
- 5.23 M beats (58 %) are inside AF.
- The labels are semi-automatic.

| Model | S recall [CI] | S ppv [CI] | V recall [CI] | V ppv | macro-F1 [CI] | AF false-S | outside AF: S rec / ppv, V rec | decision ECE | top-label ECE | Brier | log loss | capture / review |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **round 3** | 0.889 [0.836, 0.933] | 0.075 [0.042, 0.117] | 0.722 [0.641, 0.811] | **0.349** | **0.494** [0.439, 0.549] | 0.303 | 0.889 / 0.636, 0.732 | 0.083 | **0.031** | **0.093** | **0.170** | **0.988** / 37.1 % |
| round 2 | 0.889 [0.839, 0.930] | 0.075 | **0.730** [0.651, 0.817] | 0.327 | 0.488 [0.432, 0.543] | 0.303 | 0.889 / 0.645, 0.744 | **0.064** | 0.064 | 0.351 | 0.675 | 0.983 / 36.2 % |
| round 1 | 0.816 | 0.070 | 0.690 | 0.285 | 0.460 | 0.292 | 0.816 / 0.497, 0.756 | 0.086 | 0.086 | 0.382 | 0.681 | 0.945 / 28.6 % |
| B2r | 0.861 | 0.071 | 0.427 | 0.249 | 0.422 | 0.290 | 0.861 / 0.413, 0.455 | 0.061 | 0.061 | 0.477 | 1.197 | 0.947 / 37.7 % |
| B0 (all N) | 0 | — | 0 | — | 0.328 | 0 | — | — | — | — | — | — |

**Paired round 3 − round 2 (record bootstrap):**
- S recall 0.000 [−0.006, +0.005].
- V recall **−0.008 [−0.014, −0.001]**: small but credible, worse.

**Errors:**
- False S 1.66 M (round 2: 1.66 M), almost all inside AF.
- False V 179 k (round 2: 199 k).
- V→S 29.8 k (round 2: 28.9 k).

**Spread:**
- 52 records have ≥ 5 S beats: median S recall 0.92, 3 below 50 %.
- 81 records have ≥ 5 V beats: median V recall 0.75, **27 below 50 %**.

**End-to-end (app detector):**
- Detector sensitivity 0.997, **ppv 0.912**: 9 % extra detections on these 24-h Holter recordings.
- S 0.879 / 0.073, V 0.709 / 0.300.

### Round-1 targets on L2

| Target | round 3 | Met? |
|---|---|---|
| S recall ≥ 75.9 % | 88.9 % (CI 83.6–93.3) | yes |
| Review capture ≥ 90 % | 98.8 %, but at 37 % review | yes, with a heavy review load |
| V recall ≥ 77.7 % | 72.2 % (CI 64.1–81.1); outside AF 73.2 % | **no** |

### What L2 shows
1. **The AF problem is not solved.**
   - 30 % of non-S beats inside AF are called S: 1.66 M false alarms. Development data gave 0.198, so the development AF stratum (DS1 AF beats, a few patients) underestimated this.
   - The round-3 context features made no difference here (0.303 vs 0.303).
   - Outside AF, S precision is 0.64.
2. **V recall misses the target** on long ambulatory recordings, with wide spread across records: 27 of 81 below 50 %. Round 3 is slightly worse than round 2 here.
3. **The calibration result is mixed.**
   - Brier (0.351 → 0.093), log loss (0.675 → 0.170) and top-label ECE (0.064 → 0.031) improve strongly.
   - The preregistered decision ECE gets **worse** (0.064 → 0.083) and fails the development C4 bound of 0.03.
   - Likely cause: in AF the balanced model decides S, while vector scaling, fit on development priors, gives that S decision a shown confidence that does not match its accuracy in AF. This is reported, not fixed: the benchmark is consumed.
4. F cannot be assessed (no F beats).

## Overall verdict of the locked runs
- **L1 (new patients + new leads):** round 3 ≥ round 2 on S and macro-F1, with clearly better calibration. V recall is slightly lower, not significantly. All three round-1 targets are met on point estimates.
- **L2 (AF, 24-h Holter):** round 3 ≈ round 2. The V target is missed, AF false-S stays at 30 %, and decision calibration regresses while the other calibration metrics improve.
- **No retuning follows.** Any further round needs another untouched benchmark.

