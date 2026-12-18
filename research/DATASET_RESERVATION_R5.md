# Round 5 — Dataset Suitability and Benchmark Reservation

All earlier benchmarks are consumed:
- MIT-BIH DS2 (round 1/2);
- INCART (round 2);
- European ST-T and Long-Term AF (round 3);
- VitalDB Arrhythmia L4 (round 4).

Development data already used: MIT-BIH DS1, svdb, afdb (AF model), Noise Holter DB (NH), ltdb, nstdb. None
of these can be an independent benchmark.

## Candidates assessed (documentation only; no labels read)
| # | Dataset | Beat labels | Patients | Signal | Setting | Licence / access | Decision |
|---|---|---|---|---|---|---|---|
| 1 | **MGH/MF Waveform DB** 1.0.0 | `.ari` "beat and event labels"; symbol set not documented; authors: "likely to contain a small number of errors" | 250 | 360 Hz (from 1440), 3 ECG leads + pressures, 12–86 min | ICU, operating room, cath lab; Massachusetts General Hospital; analog tape era | ODC-By 1.0, open | **L5-B primary beat-level**, conditional on pre-declared eligibility |
| 2 | **SHDB-AF** 1.0.1 | No S/V classes. Beat-level rhythm intervals (AFIB 2.51 M beats / 809 intervals, AFL, AT, PAT/NOD) in `.atr`; R peaks in `.qrs` | 122 subjects / 128 recordings; 98 recordings (93 subjects) rhythm-annotated | 2 channels (modified CC5, NASA), digitised at 125 Hz, provided at 200 Hz, ~24 h | Outpatient Holter, Japan, 2019–2023, Fukuda | ODC-By 1.0, open | **L5-AF rhythm-level**: AF false-S and AF-state only. Explicitly not a beat-class benchmark |
| 3 | Icentia11k | N/S/V/Q, AF/AFL | 11,000 | 250 Hz, single lead | ambulatory, Canada | CC BY-NC-SA 4.0 | rejected again (the non-commercial licence is ambiguous for a company screening exercise; owner's call to override) |
| 4 | Holtercare-23K (arXiv 2026) | 18 beat categories | 788 cases | 3 leads, 13–24 h | China, 2026 | raw signals not released (QA pairs only) | rejected (no signals) |
| 5 | Leipzig Heart Center ECG-DB 1.0.0 | WFDB beats incl. A, V, F; rhythm incl. AVRT/AVNRT | 39 | 977 Hz, 12-lead + intracardiac | EP studies, paediatric/CHD, with pacing stimulation | ODC-By 1.0 | rejected (39 patients; non-physiological stimulation; population far from use case). Possible supplementary analysis only |
| 6 | PTB-XL / Chapman-Shaoxing / Georgia (10-s 12-lead) | record-level statements (PVC, PAC, AFIB) | 10–19 k | 500 Hz, 10 s | resting ECG | CC BY 4.0 | rejected as primary (no beat labels; 10 s gives no rhythm context). Not used |
| 7 | CPSC 2020 | S and V beats | 10 | 400 Hz, 24 h | Holter, China | research use | rejected (10 patients) |
| 8 | Long-Term ST DB | beat labels | 80 | 250 Hz | Holter | ODC-By | rejected (contains unlisted edb recordings, which are consumed) |
| 9 | Sudden Cardiac Death Holter | partly unaudited | 23 | 250 Hz | Holter | ODC-By | rejected (incomplete audits; few patients) |

## Why this pair
- **Beat level.** No open, licence-compatible, independent, beat-labelled Holter dataset with many
  patients remains. MGH/MF is the only large (250-patient) beat-labelled option. It adds:
  - a new institution, era and recording chain (tape, 1440 → 360 Hz);
  - mixed ICU / OR / cath-lab physiology.
- **AF.** SHDB-AF is the largest independent AF source with beat-aligned rhythm labels. It is a new
  country, device and lead configuration (CC5/NASA). AF false S, the dominant failure, can be measured on
  93 subjects without needing S/V classes.

## Risks, declared before any label is read
1. **MGH/MF label set and quality are undocumented.**
   - The S class may be absent or sparse, so eligibility thresholds are pre-declared.
   - If S is ineligible, L5-B reports V only, and S is "not measurable"; no other dataset is substituted.
2. **MGH/MF annotation errors.** Results are reported with this caveat. Detector agreement is
   checked label-free first.
3. **Lead choice in MGH/MF.** The app rule applies (MLII, else II, else first channel), with MGH lead
   names normalised (`ECG lead II` → `II`).
4. **SHDB-AF beat positions** come from `.qrs` (automatic detector, then manual rhythm annotation).
   - "(N" intervals include unlabelled other rhythms, so S calls outside AF cannot be scored as false.
   - V beats inside AF are unlabelled. A V call is not an S call, so AF false-S is unaffected; the
     V-call rate in AF is reported descriptively.
5. **Timebase and fiducial.** A label-free detector check (Se ≥ 0.99) must pass before any model run
   (round-4 lesson).
6. **Setting overlap with L4.** The MGH OR/ICU setting resembles L4's intraoperative one. Diversity comes
   from era, site and recording chain, not setting.

## Sources
- https://physionet.org/content/mghdb/1.0.0/
- https://physionet.org/content/shdb-af/1.0.1/
- https://physionet.org/content/leipzig-heart-center-ecg/1.0.0/
- https://arxiv.org/html/2608.19297v1 and https://github.com/ZJU4HealthCare/Holtercare-Bench
- https://physionet.org/content/icentia11k-continuous-ecg/1.0/
