# Development Roadmap

| # | Stage | Deliverable | Test / acceptance | Risk & rollback |
|---|---|---|---|---|
| 1 | Data download | `scripts/download_data.py` | 48 mitdb + 3 nstdb records present | PhysioNet timeouts → retries, resumable |
| 2 | Data + DSP | `data.py`, `dsp.py` | AAMI counts match literature (DS1≈51k, DS2≈49.7k); detector Se/+P on DS2 | wrong mapping → unit tests on symbols |
| 3 | Features + dataset cache | `features.py`, `build_dataset.py` | shapes, no NaN, unit tests | |
| 4 | Baselines | B0, B1, B2 in DS1 grouped CV | numbers recorded in project_memory/EXPERIMENT_LEDGER.md | |
| 5 | Candidates | LGBM, CNN, record-normalised variants, ensemble | grouped-CV S/V recall, macro-F1, multiple seeds | CNN too slow on CPU → reduce epochs/size |
| 6 | Selection | ARCHITECTURE_SELECTION_REPORT.md | evidence table | |
| 7 | Final training + calibration | `models/` | ECE before/after | |
| 8 | DS2 evaluation | `results/` json + figures | criteria P1–P4, S1–S3 | |
| 9 | Noise robustness | results/noise.json | curve produced | |
| 10 | App | `app.py` | F1–F8 manual + pytest pipeline tests | |
| 11 | Verification, adversarial review | verification/*.md | claim register complete | |
| 12 | README, model card, memory docs, commits | | | |
Dependencies: 1→2→3→4→5→6→7→8→(9,10)→11→12.

## Round 2 (2026-12-16) — done
| Step | Result |
|---|---|
| Freeze protocol (INCART reserved, svdb → dev, DS2 = inspected holdout) | done before any experiment |
| Dev pool + AF model (afdb) | done |
| Hypotheses H1–H5 under grouped CV (14 configs + 5 ensembles, 3 seeds) | done — H1 (data) accepted, H2/H3 no gain, H5 only in ensemble |
| Selection by frozen rule → final training → one-time INCART + DS2 evaluation | done |
| Verification (41 tests, clean venv reproduction, CRLF bug fix), docs, memory | done |

## Round 3 (proposed, not started)
1. Reserve a new benchmark (European ST-T DB or LTAFDB subset) before any work.
2. Calibration study on dev strata (per-source temperature, class-wise ECE).
3. P-wave / onset features for sustained and non-premature S rhythms; atrial-activity features for AF.
4. Add F recall to the selection constraints.
