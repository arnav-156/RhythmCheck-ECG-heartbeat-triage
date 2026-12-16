# Release Status — 2026-12-16

| Check | Result |
|---|---|
| Tests | 41 passed ×3 (dev env); 40 passed + 1 torch skip (clean venv from requirements.txt) |
| Browser | Desktop: all three tabs render, results tables correct. 375 × 812: AF demo 210 shows the irregular-rhythm warning; the AF-gate toggle reduces S calls 7 → 3 with beats still flagged |
| Model artefacts | models/lgbm.txt 3.5 MB, cnn.npz 132 KB, af_lgbm.txt 352 KB, predictor.json; round1/ 1.1 MB. LF-only; load verified after a simulated CRLF checkout |
| Serving cost | load 3.5 s, 60-s ECG 0.1 s, 30-min 2.5 s / 156 MB; no torch |
| Secrets / sensitive files | Scanned staged files for keys, tokens, passwords, private keys and personal e-mail: none. No data/, .dat/.atr or OOF files staged; largest file 60 KB |
| Data redistribution | No database files in git (data/ ignored). Demo: 60-s excerpts of 6 MIT-BIH records (ODC-By 1.0, attributed). INCART/svdb/afdb: ODC-By 1.0, not redistributed |
| GitHub | origin = https://github.com/arnav-156/RhythmCheck-ECG-heartbeat-triage (public) |
| Deployment | NOT DONE — needs the author's Streamlit Community Cloud login (BLOCKERS.md) |
