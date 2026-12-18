# Round 6 dataset research (Phase 1)

**Date:** 2026-12-19.

**Sources.** Each candidate was checked in two ways:
- **Listing and header.** `RECORDS`, the first record's `.hea`, and which annotation files exist were read
  from the PhysioNet open-data mirror (`physionet-open.s3.amazonaws.com`).
- **Dataset page.** The PhysioNet page was read for Icentia11k and CPSC 2021 (`physionet.org/content/...`).

No annotation file of any candidate was opened at this stage.

**Excluded because consumed or unusable** (BENCHMARK_REGISTRY):
- mitdb DS1/DS2, svdb, incartdb, edb, ltafdb;
- VitalDB Arrhythmia, SHDB-AF, MGH/MF.

**Excluded because they are development data:** nhdb, ltdb, afdb, nstdb.

**ltstdb** stays rejected. It contains edb recordings (round-3 finding), and its `1.0.0` listing is no
longer at the mirror path.

## Candidates
| Dataset | Verified facts | Beat labels | AF | Subjects | Fit |
|---|---|---|---|---|---|
| **Icentia11k 1.0** | CardioSTAT single-lead chest wearable, "modified lead 1", 250 Hz; segments of 2^20+1 samples (~70 min); 11 000 patients, up to 50 random segments each; Ontario, 2017–18; age 62 ± 17; technologist full-disclosure review, approved by a senior technologist. CC BY-NC-SA 4.0. Published SHA256SUMS | N, S ("PAC"), V ("PVC"), Q (undefined; **24 % of all beats**), at the R time point | (AFIB, (AFL rhythm regions | 11 000 | **Best**: new device, lead, country and setting (ambulatory wearable); beat-level S and V; patient IDs |
| **CPSC 2021 1.0.0** | 12-lead Holter or 3-lead wearable; lead I + II extracted; 200 Hz; 1 436 records (Training sets I + II); 105 subjects (54 + 51 distinct ids); AF classes non-AF / persistent / paroxysmal. CC BY 4.0. Published SHA256SUMS (1 425 `.dat` files listed) | Beat annotations (R location and type) stated; symbols not listed on the page | AFIB / AFL rhythm flags | 105 | **Good rhythm-level AF set**: paroxysmal AF with transitions, a different source from SHDB-AF / ltafdb (the page names no other database) |
| sddb 1.0.0 | 23 records, 2 ch, 250 Hz, `.atr` + `.ari` | yes | not assessed | 23 | Too few subjects for S CIs; possible backup for V |
| nsrdb 1.0.0 | 18 records, 128 Hz, `.atr` | yes (normal-rhythm subjects) | no | 18 | Few S/V; useful only for false-positive rate |
| stdb 1.0.0 | 28 records, 360 Hz, `.atr` | yes | not assessed | ≤ 28 | Small; exercise ST, few ectopics expected |
| chfdb 1.0.0 | 15 records, 250 Hz, `.ecg` only | automatic beat file | no | 15 | Unreviewed beats; small |
| cudb / vfdb | 35 / 22 records, 250 Hz | rhythm (VF/VT) | no | 35 / 22 | No beat classes |
| afpdb | 300 records, 128 Hz, `.qrs` only | detector output only | AF-onset prediction | — | No beat classes |
| butqdb | 36 records; signal-quality annotations | no | no | — | Possible future dev data for noise; not a benchmark |
| LUDB 1.0.1 | 200 × 10 s, 12-lead, 500 Hz | delineation | rhythm | 200 | 10 s only; no ectopy statistics |

## Ranking and selection
1. **L6-B: Icentia11k, a seeded random sample of patients.**
   - It is the only untouched open dataset with beat-level S and V, thousands of patients, a new device
     and lead, and patient IDs.
   - **Size.** The full set is 1.1 TB, so a patient-level sample is reserved: 800 patients × 1 random
     segment, about 1.7 GB and roughly 4 M beats.
   - **Why 800 × 1 and not 400 × 2.** For the same download this doubles the number of independent
     patients. The patient is the unit of the bootstrap.
   - **Q class.** Q covers 24 % of beats and its meaning is not documented. It is excluded from the
     evaluation population, as AAMI Q is in every earlier round. The Q share is reported, and precision is
     stated as "among N/S/V-labelled beats".
   - **S definition.** S is labelled "PAC", i.e. premature. Sustained non-premature atrial rhythms are
     therefore unlikely to be labelled S. L6-B cannot test track B. This is stated in advance.
   - **AF.** Icentia AF intervals give a second AF false-S estimate on a new device.
2. **L6-AF: CPSC 2021, all records with `.dat/.hea/.atr`.**
   - Rhythm-level AF false-S on paroxysmal and persistent AF.
   - Transitions into and out of AF are available.
3. **No backup reserved.** sddb, nsrdb and stdb are too small for patient-level CIs on S. If L6-B fails
   its gate, the round has no beat-level external test. This is reported, not replaced.

## Known limitations of the selection (stated before any label is read)
- **Icentia:**
  - The population is clinically referred (mostly arrhythmia work-ups), not random.
  - Labels come from a commercial semi-automatic workflow.
  - Q is undocumented.
  - Single lead, chest wearable.
  - The licence is non-commercial, which is acceptable for research. Data are never committed.
- **CPSC 2021:**
  - Annotation procedure undocumented.
  - The beat symbol set is unknown until the manifest step.
  - Subject identity is inferred from the record name (`data_<n>_<seg>`); there are 105 distinct n,
    matching the 105 subjects on the page.
  - 1 436 names in RECORDS but 1 425 `.dat` files in the checksum list; only complete records are used.
