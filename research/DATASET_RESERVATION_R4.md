# Round 4 — Dataset comparison and benchmark reservation

Written 2026-12-17 **before** any round-4 benchmark label, label count or model output was read and
before any round-4 experiment. Facts come from the PhysioNet / VitalDB pages read the same day (URLs
at the end). Where a page did not state a fact, the table says "not stated".

## Why a new benchmark is needed
All four earlier benchmarks are consumed: MIT-BIH DS2 (3 looks), INCART (round 2), European ST-T
(edb) and Long-Term AF (ltafdb) (round 3). None of them may guide round-4 decisions. Round 4 needs a
benchmark that is:
1. a patient population independent of mitdb, svdb, afdb, incartdb, edb and ltafdb;
2. labelled **beat by beat** with N / S / V (F is a bonus) — a rhythm-only set is not a beat benchmark;
3. rich in AF with beat labels inside AF (the round-3 AF false-S finding);
4. licensed for research evaluation without ambiguity.

## Candidates
| # | Dataset | Beat-type labels | Subjects | fs / leads | Duration | AF labels | Label quality | Licence | Overlap / problem | Decision |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **VitalDB Arrhythmia Database 1.0.0** (PhysioNet, Feb 2026) + raw ECG from **VitalDB 1.0.0** | Yes: Normal, Supraventricular, Ventricular, Unclassifiable, per R-peak, in annotated segments (~20 min per case); Noise segments carry no beats | 482 surgical cases (subject ids in VitalDB `clinical_data.csv`) | 500 Hz, lead II (`SNUADC/ECG_II`) and V5 | ~20 min annotated per case, inside multi-hour surgical records | Yes: rhythm label per beat, AF in 111 cases (163,270 beats per the page) | Deep-learning pre-screen, then ≥ 2 of 5 anesthesiologists per segment, consensus; κ 0.93 | CC BY 4.0 (annotations and VitalDB waveforms), open | Seoul National University Hospital, intraoperative — no stated overlap with any earlier set. The pre-screening network was trained partly on MIT-BIH (selection bias risk, below). No F class | **L4 primary benchmark** |
| 2 | Noise Holter Database 1.0.0 (PhysioNet, Nov 2026) | Yes, WFDB `.atr` (N, S, V, …) per strip | 258 distinct subjects | 200 / 256 Hz, 2 leads, 4 Holter devices | 6,255 strips, ~35 h total (~20 s per strip) | AF 379 strips, AFL 122 | SyneScope automatic, cardiologist-corrected QRS and validated events; second expert on 2,166 events, κ 0.83 | ODC-By 1.0 | France (Neuilly-sur-Seine), single centre; strips are short so record-level context is weak | **Development** (ambulatory devices, graded noise, beat-labelled AF) |
| 3 | MIT-BIH Long-Term ECG DB (ltdb) | Yes (`.atr`) | 7 | 128 Hz, 2 leads | 14–22 h | not used | MIT-BIH reviewed | ODC-By 1.0 | BIH Holter library, possible population overlap with mitdb | **Development** (long-recording V drift), never a benchmark |
| 4 | Long-Term ST DB (ltstdb) | Yes (`.atr`, manually corrected) | 80 | 250 Hz, 2–3 leads | 21–24 h | rhythm changes annotated; AF not stated | 3-site expert review, consensus | ODC-By 1.0 | "Ten additional recordings" come from the European ST-T (edb) collection and the page does not list which (only s20021 = e0113). edb is consumed, so the overlap cannot be removed reliably | rejected |
| 5 | Icentia11k | Yes: N, S, V, Q (24 % Q) | 11,000 | 250 Hz, modified lead I | ~70 min × ≤ 50 segments | AF, AFL | technologist + senior technologist | **CC BY-NC-SA 4.0** | The non-commercial licence is ambiguous for a company screening exercise (same finding as round 3); 1.1 TB | rejected (licence) |
| 6 | MGH/MF Waveform DB | "beat and event labels" in `.ari`; class set and review process not stated | 250 | 360 Hz, 3 ECG leads | 12–86 min | not stated | "likely to contain a small number of errors" | ODC-By 1.0 | ICU/cath-lab; beat classes unverified from the page | rejected (VitalDB dominates on every criterion) |
| 7 | SHDB-AF | No per-beat S/V types (rhythm categories only) | 122 | 125/200 Hz | 24 h | Yes | expert | ODC-By 1.0 | Cannot measure S/V recall | rejected (rhythm-level only; not silently used as a beat benchmark) |
| 8 | Sudden Cardiac Death Holter (sddb) | audited for 12 of 23 only | 23 | 250 Hz | 24 h | — | incomplete | ODC-By 1.0 | from the Malignant Ventricular Arrhythmia DB | rejected |
| 9 | Earlier sets (mitdb, svdb, afdb, incartdb, edb, ltafdb) | — | — | — | — | — | — | — | development or consumed | not eligible |

### Why VitalDB Arrhythmia is the primary benchmark
- Largest independent beat-labelled population available with an unambiguous licence (482 cases).
- It covers the three round-4 questions at once: S, V **and AF with beat labels inside AF** (111 cases).
- Its lead (II) is the lead the app selects by default, so lead shift is not confounded with
  population shift (edb was the opposite).
- Two independent physician labels per segment with consensus: label quality at least as good as
  ltafdb's technician review.

### Known risks of L4 (stated before any look)
- **Setting shift:** intraoperative monitoring (anaesthesia, electrocautery noise), not ambulatory Holter.
  L4 results do not transfer automatically to ambulatory use.
- **Selection bias:** annotated segments were pre-screened by a network partly trained on MIT-BIH;
  beats resembling MIT-BIH may be over-represented. This could flatter an MIT-BIH-trained model.
- **Partial annotation:** only ~20 min per case are labelled and the page says the set "does not
  represent a continuous, exhaustive record of every beat". End-to-end (detector) metrics are therefore
  computed only inside annotated spans (rule in the protocol), and extra detections outside them are
  not counted.
- **No F class**: F recall cannot be measured on L4.
- **Short context:** the analysis window per case is the annotated span plus margins, not 24 h.
- **Subject vs case:** one subject may have several surgeries. Bootstrap resamples VitalDB `subjectid`.

### Why Noise Holter is development, not a second benchmark
The round-3 lesson was that the development AF stratum (3,789 AF beats in DS1 + svdb) under-estimated
AF false-S (dev 0.20 vs ltafdb 0.30). AF work cannot be developed honestly without beat-labelled AF
data in development. Noise Holter gives beat-labelled AF from ambulatory Holter devices plus
expert-graded noise, and its population (France, ambulatory) differs from L4 (Korea, intraoperative),
so developing on it does not leak into L4. The cost is that round 4 has no ambulatory benchmark: this
is stated as a limitation of every round-4 claim.

## Sources (read 2026-12-17)
- https://physionet.org/content/vitaldb-arrhythmia/1.0.0/ and its README.md
- https://physionet.org/content/vitaldb/1.0.0/ ; https://vitaldb.net/dataset/ (DUA: CC BY 4.0)
- https://physionet.org/content/noise-holter-database/1.0.0/ and README.md
- https://physionet.org/content/ltstdb/1.0.0/
- https://physionet.org/content/icentia11k-continuous-ecg/1.0/
- https://physionet.org/content/mghdb/1.0.0/
- https://physionet.org/content/shdb-af/1.0.1/ ; https://physionet.org/content/sddb/1.0.0/
