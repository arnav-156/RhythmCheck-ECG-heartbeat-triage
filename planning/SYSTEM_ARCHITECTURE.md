# System Architecture

```
            ┌────────────── offline (scripts/) ──────────────┐
 PhysioNet ─▶ download_data.py ─▶ data/mitdb, data/nstdb
                   │
            build_dataset.py: per record → filter → beats (ref R-peaks) → features → cache npz
                   │
            experiments.py: patient-grouped CV on DS1 → model selection
                   │
            train_final.py: fit on DS1, temperature on DS1 held-out patients → models/
                   │
            evaluate.py: DS2 metrics, confusion, calibration, end-to-end, noise → results/
            └───────────────────────────────────────────────┘

            ┌────────────── online (app.py, Streamlit) ─────┐
 upload / demo ─▶ io.load_csv | io.load_wfdb ─▶ (signal, fs)
                ─▶ pipeline.analyze(): resample 360 Hz → band-pass → detect R-peaks
                   → features → model.predict_proba → temperature → triage flags
                ─▶ plotly waveform with highlighted beats, table, summary
            └───────────────────────────────────────────────┘
```

## Modules (package `rhythmcheck/`)
| Module | Responsibility | Interface |
|---|---|---|
| `data.py` | record lists DS1/DS2, AAMI mapping, load record + annotations | `load_record(rec) -> (sig, fs, ann_samples, ann_labels)` |
| `dsp.py` | resample, band-pass, R-peak detection, peak refinement | `preprocess(sig, fs) -> sig360`, `detect_beats(sig360) -> idx` |
| `features.py` | beat windows + RR + record-normalised features | `extract(sig360, r_idx) -> (X_wave, X_feat)` |
| `model.py` | model wrappers, temperature scaling, save/load | `Classifier.predict_proba(X)` |
| `metrics.py` | per-class P/R, confusion, ECE, reliability bins | pure functions |
| `pipeline.py` | end-to-end analyze for the app | `analyze(sig, fs) -> BeatTable` |
| `io.py` | CSV/WFDB parsing with validation | raises `InputError` with user-facing message |

## Error handling
All user input passes through `io.py`; it raises `InputError` (empty, non-numeric, too short
< 10 s, too long > 30 min, NaN-only, flat signal, fs out of 100–2000 Hz). App catches
`InputError` and shows the message.

## Storage
Models (< 5 MB) committed under `models/`; data never committed (`.gitignore`). Demo segments
(short CSV excerpts of DS2 records, ODC-By licence of MIT-BIH, attributed) committed.
