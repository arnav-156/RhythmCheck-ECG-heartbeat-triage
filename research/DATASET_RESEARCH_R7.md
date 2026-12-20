# Round 7 dataset research

Written before any Round-7 benchmark label was parsed and before any model was run on these data. Page and
archive facts come from the linked sources. Items marked "not stated" could not be confirmed.

## What Round 7 needs
1. A **beat-level** set with V labels, real ambulatory noise and patient ids: V recall and false V per hour.
2. An **AF-transition** set: AF onset and offset times in many patients.
3. Neither may be a consumed set (MIT-BIH DS1/DS2, svdb, INCART, European ST-T, LTAFDB, VitalDB, SHDB-AF,
   MGH/MF, Icentia11k, CPSC 2021) or a development set (ltdb, Noise Holter DB, AFDB, nstdb).

## Candidates reviewed
The PhysioNet open-data index was listed in full (268 entries on 2026-12-20) and screened by file types.

| Dataset | Content | Beat classes | Rhythm | Patients | Access | Verdict |
|---|---|---|---|---|---|---|
| **CPSC 2020** training set ([paper DOI](https://doi.org/10.1166/jmihi.2020.32892663), [reader with format notes](https://github.com/DeepPSP/torch_ecg)) | 10 single-lead wearable recordings, about 24 h each, 400 Hz | positions of PVC and SPB only; all other beats are unlabelled | 3 of 10 patients have AF (record level) | 10 | public archive; licence not stated | **reserved, L7-V** |
| **IRIDIA-AF** 1.0.1 ([Zenodo](https://doi.org/10.5281/zenodo.8405941), [paper](https://www.nature.com/articles/s41597-023-02621-1)) | 167 two-lead Holter records, 19–95 h, 200 Hz, Belgium | none | AF onset and offset, reviewed by a cardiologist and a cardiac nurse | 152 | CC BY 4.0 | **reserved, L7-AF** (60-patient random subset) |
| **nsrdb** 1.0.0 ([PhysioNet](https://physionet.org/content/nsrdb/1.0.0/)) | 18 two-lead long-term records, 128 Hz | every beat | none | 18 | ODC-By 1.0 | **reserved, L7-N**: false-alarm burden in people without significant arrhythmia, with full attribution |
| sddb 1.0.0 | 23 Holters | audited `.atr` for 12 of 23 | partly | 23 | open | rejected in round 4 (audit incomplete); still rejected |
| Leipzig Heart Center ECG 1.0.0 ([PhysioNet](https://physionet.org/content/leipzig-heart-center-ecg/1.0.0/)) | 39 electrophysiology-study ECGs, 977 Hz | every beat, two experts | yes | 39 | open | rejected: children and congenital heart disease, pre-excitation and paced beats (12 %); outside the intended use, so a failure would not be interpretable |
| BUT QDB 1.0.0 ([PhysioNet](https://physionet.org/content/butqdb/1.0.0/)) | 18 long single-lead records, 15 people, quality labels | none | none | 15 | open | rejected as a benchmark: without beat labels neither V recall nor false V can be attributed |
| MUSIC 1.0.1 ([PhysioNet](https://physionet.org/content/music-sudden-cardiac-death/)) | 936 Holters, heart failure | no annotation files found in the first 1,000 listed objects | none | 992 | open | rejected: no beat labels |
| SHAREE, nsr2db, chf2db | automatic QRS or RR only | no V labels suited to this task, or no signals | none | 139 / 54 / 29 | open | rejected |
| ahadb sample | 2 records | yes | — | 2 | open | rejected: size |

## Limits of the chosen sets (stated before use)
- **CPSC 2020 has 10 patients.** Patient-level confidence intervals will be wide, and some patients have almost
  no V beats. It can contradict a development result; it cannot establish one precisely.
- **CPSC 2020 does not mark normal beats.** A V call that matches no V or S label may sit on a normal beat, an
  unclear beat or an extra detection. These cannot be separated, so the split is `NOT_MEASURABLE` there. The
  total false V per hour and V recall are measurable.
- **Published counts were seen.** The reader's documentation lists the number of S and V beats per CPSC 2020
  record. They were read during this search, before reservation. No signal, position or model output was.
- CPSC 2020 comes from the group behind CPSC 2021 (consumed in round 6). Patient overlap is neither stated nor
  excluded.
- **IRIDIA-AF has no beat types.** S recall near transitions is `NOT_MEASURABLE`; only S calls inside labelled AF
  can be judged. A rhythm-level set is not used as a beat-level benchmark.
- IRIDIA-AF is 10.5 GB and this connection reached about 0.6 MB/s, so a subset was fixed from `metadata.csv`
  alone: one record per patient, 60 of 152 patients in a seeded random order, first 24-h file
  (`scripts/download_r7.py`).
- nsrdb subjects have no significant arrhythmia: V recall there is not a target.
