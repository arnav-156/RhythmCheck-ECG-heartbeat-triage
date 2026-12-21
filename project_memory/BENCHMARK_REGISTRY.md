# Benchmark Registry

Every dataset the project has touched, its role, and how many times its labels have been used for
evaluation. **A locked benchmark is never used for any development decision.** Round-3 entries were
written on 2026-12-16 **before** any round-3 benchmark label or model output was read.

## Consolidated registry at closure (2026-12-21)
Every dataset touched in rounds 1–8. "Labels inspected" means class labels were read for any purpose (counting
included). The sections below this one are the original per-round records, kept unchanged.

| Dataset | Version | Role | Subjects / records | Training | Development | Selection | Independent evaluation | Consumed | Labels inspected | Exclusions and annotation limits |
|---|---|---|---|---|---|---|---|---|---|---|
| MIT-BIH Arrhythmia DS1 | mitdb 1.0.0 | development | 22 / 22 | yes | yes | yes | no | n/a | yes | paced records 102, 104, 107, 217 excluded from DS1/DS2 |
| MIT-BIH Arrhythmia DS2 | mitdb 1.0.0 | holdout rounds 1–2 | 22 / 22 | no | round-1 detector fix was prompted by a DS2 record (disclosed) | no | rounds 1–2 (3 label looks) | yes | yes | previously inspected; not clean independent evidence; demo excerpts come from DS2 |
| MIT-BIH Supraventricular Arrhythmia (svdb) | 1.0.0 | external test round 1, development from round 2 | 78 / 78 | yes (round 2 on) | yes | yes | round 1 only | yes | yes | 128 Hz, unspecified lead |
| MIT-BIH AF (afdb) | 1.0.0 | AF rhythm model training | 25 | AF model only | yes | AF-model choice | no | n/a | rhythm labels | RR intervals and rhythm only |
| MIT-BIH Noise Stress Test (nstdb) | 1.0.0 | noise source | 3 noise records | round-6 candidate C6 only (rejected) | yes | no | no | n/a | no labels used | noise added to other records |
| St Petersburg INCART | incartdb 1.0.0 | external test round 2 | 32 / 75 | no | no | no | yes, once | yes | yes | lead II, 257 Hz |
| European ST-T (edb) | 1.0.0 | external test round 3 | 79 / 90 | no | no | no | yes, once | yes | yes | no MLII lead (lead shift); S only 0.14 % of beats |
| Long-Term AF (ltafdb) | 1.0.0 | external test round 3 | 84 records (subject count unpublished) | no | no | no | yes, once | yes | yes | semi-automatic labels; record bootstrap may give too-narrow intervals |
| Noise Holter DB | 1.0.0 | development from round 4 | 258 subjects (strips) | candidates only, none accepted | yes | yes | no | n/a | yes | S (`A`) labels excluded as unreliable (A-NH), so NH S precision is not a metric |
| MIT-BIH Long-Term ECG (ltdb) | 1.0.0 | development from round 4 | 7 | no | yes | yes | no | n/a | yes | long-record stratum |
| VitalDB Arrhythmia + VitalDB lead II | 1.0.0 / 1.0.0 | external test round 4 | 473 / 482 cases | no | no | no | yes (run 1 invalid, run 2 valid) | yes | yes | S inside AF/AFL mapped to N (A-L4MAP, declared before the run); surgical patients |
| MGH/MF Waveform | mghdb 1.0.0 | reserved round 5 | 250 / 250 | no | no | no | **never run**: failed detector validity (Se 0.978) | reserved, unusable | aggregate counts only | ICU records with offsets and T-wave triggering |
| SHDB-AF | 1.0.1 | external test round 5 | 93 / 98 | no | no | no | yes, once (rhythm level) | yes | rhythm labels | no beat types; pre-declared intervals not computed |
| Icentia11k, sampled segments | 1.0 | external test round 6 | 800 / 800 | no | no | no | yes, once | yes | yes | 24 % of beats "undefined" Q; CC BY-NC-SA 4.0 |
| Icentia11k, 1,000 further patients | 1.0 | round-8 count of AF boundaries | 1,000 | no | label count only | no | no | no longer fresh | yes (counts) | patients not in the round-6 sample |
| CPSC 2021 | 1.0.0 | external test round 6 (AF) | 105 / 1,425 | no | no | no | yes, once | yes | yes | AF target only; beat labels supplementary |
| CPSC 2020 training set | as published by the organisers | external test round 7 | 10 / 10 | no | no | no | yes, once | yes | yes | V and S positions only (N unlabelled); licence not stated; published per-record counts seen before reservation (disclosed) |
| MIT-BIH Normal Sinus Rhythm (nsrdb) | 1.0.0 | external test round 7 | 18 / 18 | no | no | no | yes, once | yes | yes | long unlabelled stretches, partly electrode-off |
| IRIDIA-AF | as published (CC BY 4.0) | external test round 7 | 60 of 152 patients | no | no | no | yes, once | yes (the other 92 are the same population) | yes | AF episode start and end only |
| Long-Term ST (ltstdb) | 1.0.0 | external test round 8 (S2 only) | 69 of 80 subjects | no | no | no | yes, once, descriptive | yes | yes | 10 declared edb recordings plus s20051 (RR-variation correlation 0.976) excluded for overlap with edb |
| PhysioNet/CinC Challenge 2017 training set | 1.0.0 | external test round 8 (S2 only) | 8,528 recordings | no | no | no | yes, once, descriptive | yes | recording labels | no beat labels (detector not measurable); people not identified, so recordings are resampled |
| BUT QDB | 1.0.0 | reserved round 8 | 15 / 18 | no | no | no | **not run, sealed** | no | **no annotation value read** | kept for a future validity gate; only checksums and headers were read |
| sddb, ltstdb (round 3–4), Icentia11k (round 3–5), SHDB-AF (round 3–4) | — | rejected as candidates in those rounds | — | — | — | — | — | — | — | reasons in the per-round sections below |

Overlap checks: ltstdb vs edb tested by RR-variation correlation (`benchmarks/r8_overlap.json`). No other cross-set
patient overlap was tested; it is unlikely between sets from different institutions but not verified (for example,
CPSC 2020 and CPSC 2021 come from the same challenge series).

## Status of all datasets
| Dataset | PhysioNet version | Role | Label looks for evaluation | Status |
|---|---|---|---|---|
| MIT-BIH Arrhythmia DS1 (22 patients) | mitdb 1.0.0 | Development (rounds 1–3) | n/a | dev |
| MIT-BIH Supraventricular Arrhythmia DB (78 patients) | svdb 1.0.0 | Development (rounds 2–3); was external test in round 1 | 1 (round 1) | dev |
| MIT-BIH AF DB (25 patients, RR + rhythm only) | afdb 1.0.0 | AF-model training (rounds 2–3) | n/a | dev |
| MIT-BIH Arrhythmia DS2 (22 patients) | mitdb 1.0.0 | Historical holdout | 3 (rounds 1, 2) | **locked, consumed** |
| St Petersburg INCART (75 records / 32 patients) | incartdb 1.0.0 | Round-2 fresh benchmark | 1 (round 2) | **locked, consumed** |
| European ST-T DB (90 records / 79 subjects) | edb 1.0.0 | Round-3 primary locked benchmark L1 | 1 (round 3) | **locked, consumed** |
| Long-Term AF DB (84 records) | ltafdb 1.0.0 | Round-3 AF locked benchmark L2 | 1 (round 3) | **locked, consumed** |
| Noise Holter DB (258 subjects, strips) | noise-holter-database 1.0.0 | Development (round 4) | n/a | dev |
| MIT-BIH Long-Term ECG DB (7) | ltdb 1.0.0 | Development, long-recording stratum (round 4) | n/a | dev |
| VitalDB Arrhythmia DB (482 cases) + VitalDB lead II | vitaldb-arrhythmia 1.0.0, vitaldb 1.0.0 | **Round-4 primary locked benchmark L4** | 2 (run 1 invalid: loader timebase bug, A-L4TIME; run 2 valid) | **locked, consumed** (2026-12-18) |
| MGH/MF Waveform DB (250 patients) | mghdb 1.0.0 | **Round-5 locked L5-B (beat-level; S and V eligible: S 19 754 beats / 158 subjects, V 20 316 / 180)** | 0 (failed the label-free validity gate: detector Se 0.978) | **unusable, not run** (reserved, never evaluated) |
| SHDB-AF (93 rhythm-annotated subjects) | shdb-af 1.0.1 | **Round-5 locked L5-AF (rhythm-level AF only; 2.65 M AF beats, 70 subjects)** | 1 (round 5, final run) | **locked, consumed** (2026-12-18) |
| Icentia11k (800 segments / 800 subjects, sha256-locked sample) | icentia11k 1.0 | **Round-6 locked L6-B (beat-level; S, V, AF eligible)** | 1 (round 6, final run) | **locked, consumed** (2026-12-19) |
| CPSC 2021 (1425 records / 105 subjects) | cpsc2021 1.0.0 | **Round-6 locked L6-AF (AF false-S target; beat labels supplementary, note N2)** | 1 (round 6, final run) | **locked, consumed** (2026-12-19) |
| Long-Term ST DB (69 subjects, first and last hour) | ltstdb 1.0.0 | **Round-8 locked L8-V (beat-level)** | 1 (round 8, S2 only) | **locked, consumed** (2026-12-20). 11 subjects excluded for overlap with edb |
| CinC 2017 training set (8,528 recordings) | challenge-2017 1.0.0 | **Round-8 locked L8-C (label per recording)** | 1 (round 8, S2 only) | **locked, consumed** (2026-12-20) |
| BUT QDB (15 people, 18 records) | butqdb 1.0.0 | **Round-8 locked L8-Q (signal quality, sample by sample)** | 0 | **reserved, sealed**: no annotation value read. Kept for a round that has a gate to judge |
| Icentia11k, label files of 1,000 further patients (seed 8) | icentia11k 1.0 | Round-8 count of AF boundaries | n/a (labels counted, no model) | counted only; not fresh any more |
| MIT-BIH AF DB (afdb) | afdb 1.0.0 | Development (AF model training since round 2; round-5 AF stratum, reported only) | n/a | dev |

## Round-3 selection protocol (why these two)
The candidates were checked against the facts on their PhysioNet pages (read 2026-12-16):
1. beat-level type annotations;
2. ≥ 20 distinct subjects;
3. documented subject identity;
4. no stated overlap with MIT-BIH arrhythmia, svdb or afdb subjects;
5. licence allows research evaluation;
6. download < 10 GB.

| Candidate | Beat-type labels | Subjects | fs | Licence | Overlap / problem | Decision |
|---|---|---|---|---|---|---|
| European ST-T (edb) | Yes. Beat-by-beat by two cardiologists independently, disagreements resolved centrally (Pisa) | 79 (90 records; multi-record subjects listed) | 250 Hz | ODC-By 1.0 | None stated with MIT-BIH. Population: ischaemic heart disease, Europe | **L1 primary** |
| Long-Term AF (ltafdb) | Yes (.atr). Automated analysis (PocketECG) manually verified by technicians, plus rhythm labels | Not stated; 84 records, treated as 84 subjects (risk below) | 128 Hz | ODC-By 1.0 | No stated overlap with afdb (afdb: Boston; ltafdb: Northwestern). Labels semi-automatic | **L2 AF-specific** |
| Long-Term ST (ltstdb) | Yes (.atr manually corrected) | 80 | 250 Hz | ODC-By 1.0 | Contains 10 recordings from the European ST-T collection (overlap with L1); MIT/BIDMC contributors; 9.5 GB | rejected |
| SHDB-AF | **No beat types** (rhythm only; .qrs automatic) | 122 | 125/200 Hz | ODC-By 1.0 | Cannot measure S recall | rejected |
| Icentia11k | Yes (N/S/V/Q; technologist-labelled) | 11,000 | 250 Hz | **CC BY-NC-SA 4.0** | Non-commercial licence is ambiguous for a company screening exercise; modified lead I wearable; 24 % of beats "undefined" Q; 188 GB | rejected (licence; could be revisited by the owner) |
| Sudden Cardiac Death Holter (sddb) | Audited .atr for only 12 of 23 records ("incomplete") | 23 | — | ODC-By 1.0 | Excerpts are the MIT-BIH Malignant Ventricular Arrhythmia DB | rejected |

**Consequences for development data:**
- No record of qtdb that comes from edb, and no part of ltstdb, may be used in round-3 development, because both overlap with L1.
- No ltafdb record may be used for development.

## Reservation procedure (executed in this order)
1. This registry and `project_memory/ROUND3_PROTOCOL.md` are written and committed.
2. `python scripts/download_data.py --extra edb ltafdb` downloads the data.
3. `python -m scripts.benchmark_r3 manifest` writes `benchmarks/r3_manifest.json`. It contains:
   - SHA-256 of every downloaded file;
   - header facts per record (fs, duration, lead names, subject id);
   - aggregate counts only: beats per AAMI class, number of subjects containing each class, and rhythm labels present.

   **No per-beat label, per-record class count, or model output is written or printed.** The manifest
   is committed.
4. Eligibility (pre-registered, checked on the aggregate counts in step 3):
   - L1 is eligible as the **S benchmark** if it has ≥ 200 S beats from ≥ 8 subjects, and as the
     **V benchmark** if it has ≥ 1,000 V beats from ≥ 15 subjects.
   - If L1 fails the S criterion, round-3 S claims rest on L2 only. This is written up as such, and
     no other dataset is substituted after seeing the counts.
   - L2 is eligible as the **AF benchmark** if ≥ 20 records contain AF-labelled beats.
5. No model is run on L1 or L2 until the round-3 final model is committed. Then
   `python -m scripts.final_eval_r3 edb` and `python -m scripts.final_eval_r3 ltafdb` run **once**, and
   all results are reported whatever they are. No retuning afterwards: a later round needs another benchmark.

## Fixed evaluation details
- **Lead:**
  - edb: chosen exactly as the shipped app does (MLII, else II, else channel 0). No lead is picked by results.
  - ltafdb: channel 0 (names not given).
- **Annotation mapping:** AAMI EC57, as in `rhythmcheck/data.py` (N: N L R e j; S: A a J S; V: V E; F: F;
  Q: / f Q). Other symbols are ignored and their counts reported. Beats within 0.25 s of a record's
  start or end are kept, as in rounds 1–2.
- **Units of analysis:**
  - edb bootstrap CIs resample **subjects** (records of one subject together; map in the manifest).
  - ltafdb resamples records, treated as subjects: PhysioNet does not state the subject count, so if
    a subject contributed two records the CI is too narrow. This is noted.
- **AF stratum:** beats whose rhythm annotation is (AFIB or (AFL.
- **Metrics:**
  - per-class Se/+P/F1;
  - macro-F1(N,S,V);
  - review capture (S+V+F) and workload at the frozen τ, plus the τ curve;
  - top-label ECE, class-wise ECE, Brier score and log loss;
  - per-subject S/V recall;
  - AF false-S rate (non-S beats inside AF called S);
  - detector Se/+P;
  - end-to-end metrics with the app's detector.
- **Compared on the same reference beats:**
  - the round-3 final model;
  - the round-2 deployed model (`models/round2/`);
  - the round-1 model;
  - baselines B2r (linear, RR + morphology) and B0 (all normal), both fit on the same development patients.
- **Targets carried over from round 1** (`planning/SUCCESS_CRITERIA.md`):
  - S recall ≥ 75.9 %;
  - review capture ≥ 90 %;
  - V recall ≥ 77.7 %.

  They are judged on L1 (S only if L1 is S-eligible) and on L2 outside AF.

## Known risks of these benchmarks
- edb leads are mostly V4/V5/MLIII-type placements, not MLII. This is a lead shift the model has never
  seen, so L1 measures robustness to lead change as well as to new patients.
- edb excerpts were chosen for ST/T episodes (ischaemia), so S-beat prevalence may be low (hence the
  eligibility rule).
- ltafdb labels are semi-automatic (PocketECG + technician review), so label noise is likely higher
  than in MIT-BIH. ltafdb is 128 Hz, the same as svdb.

## Eligibility results (aggregate manifest `benchmarks/r3_manifest.json`; no model has been run on either set)
| Set | Records / subjects | N | S (subjects) | V (subjects) | F | Records with AF beats | Eligible |
|---|---|---|---|---|---|---|---|
| L1 edb | 90 / 79 | 784,633 | 1,095 (58) | 4,467 (46) | 354 (14) | 1 | **S: yes** (≥ 200 from ≥ 8), **V: yes** (≥ 1000 from ≥ 15) |
| L2 ltafdb | 84 / 84 (assumed) | 8,710,873 | 152,332 (53) | 132,679 (84) | 0 | 83 | **AF: yes** (≥ 20 records) |

- ltafdb: all 84 records at 128 Hz, about 24 h each (1,098–1,574 min). The only non-AAMI symbol is `"`
  (5,959 comment annotations), which is ignored. Rhythm labels: AFIB 5.23 M beats, normal 3.43 M,
  SBR 148 k, other minor ones.
- Download integrity: the first ltafdb download dropped 6 `.dat` files after connection resets. A resumed
  download completed them, and SHA-256 sums are in the manifest.
- The ltafdb manifest was committed before any round-3 model was frozen or run on it.

---

# Round 4 reservation (written 2026-12-17, before any round-4 benchmark label or model output was read)

Full comparison of 9 candidates: `research/DATASET_RESERVATION_R4.md`. Protocol: `ROUND4_PROTOCOL.md`.

| Decision | Dataset | Reason in one line |
|---|---|---|
| **L4 primary (locked)** | VitalDB Arrhythmia + VitalDB `SNUADC/ECG_II` | 482 independent cases, beat-level N/S/V/Q with 2-physician consensus, AF in 111 cases, lead II, CC BY 4.0 |
| Development | Noise Holter DB | beat-labelled AF and graded noise from 4 ambulatory devices; needed because CORE has only 3,789 AF beats |
| Development | ltdb | 7 long (14–22 h) records for V drift analysis |
| Rejected | ltstdb | contains 10 unlisted edb (consumed) recordings |
| Rejected | Icentia11k | CC BY-NC-SA licence ambiguity (unchanged from round 3) |
| Rejected | SHDB-AF | rhythm-level only, no beat types |
| Rejected | MGH/MF, sddb | beat-class set / audit incomplete or unstated |

## Reservation procedure (in this order)
1. This section, `ROUND4_PROTOCOL.md` and `research/DATASET_RESERVATION_R4.md` are committed.
2. `python -m scripts.benchmark_r4 download` fetches the annotation package and the matching `.vital`
   files (SHA-256 checked against PhysioNet).
3. `python -m scripts.benchmark_r4 manifest` writes `benchmarks/r4_manifest.json`: file checksums, case →
   subject map, window lengths, code strings, and **aggregate** counts only (beats per class, subjects
   per class, AF subjects, excluded beats). No per-case class count and no model output.
4. Eligibility is checked on those aggregates by the fixed rule in `ROUND4_PROTOCOL.md`.
5. No model runs on L4 until the round-4 model is committed; then one final run.

**Round-4 consequences:** no VitalDB waveform of any case (annotated or not) may be used in development.


## Round-5 reservation (2026-12-18)
- L5-B = MGH/MF (beat-level) and L5-AF = SHDB-AF (rhythm-level, AF false-S only). See
  `research/DATASET_RESERVATION_R5.md` and `project_memory/ROUND5_PROTOCOL.md`.
- Procedure:
  1. download with checksum verification, without reading annotations;
  2. commit `benchmarks/r5_reservation.json` (records, subjects, checksums);
  3. manifest (aggregate label counts, vocabulary, eligibility);
  4. label-free validity gate (detector Se ≥ 0.99);
  5. one final run after the round-5 pick is committed.
- No VitalDB, MGH/MF or SHDB-AF waveform may be used in development.

## Round-7 reservation (2026-12-20): L7, consumed
- L7-V = CPSC 2020 training set (10 patients; V and S positions only; licence not stated). L7-N = nsrdb (18 subjects).
  L7-AF = IRIDIA-AF, 60 random patients, first day (CC BY 4.0).
- Files: `benchmarks/r7_reservation.json` (checksums), `r7_validity.json` (gate, all three parts passed), `r7_manifest.json`
  (label counts). Report: `research/DATASET_RESERVATION_R7.md`.
- Run once on 2026-12-20 with S2. Not to be used for a new test or for selection.
- Rejected: sddb (incomplete beat audit), and others in `research/DATASET_RESEARCH_R7.md`.
