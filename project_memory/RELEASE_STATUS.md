# Release Status — 2026-12-21 (round 9: closure audit; project closed)

| Item | Status |
|---|---|
| Deployed model | S2 unchanged; byte-identical to `5b28f2a` and to `benchmarks/r8_pick.json` (`results/r9/closure_checks.json`) |
| Serving code | inference unchanged (decisions hash equal to round 8). Changed: app wording only (model identity, class meanings, electrode-off notice, round-7 table, closure note) |
| Tests | dev environment: 90 passed, 1 skipped, 3 strict expected failures. Fresh clone, clean serving venv (numpy 2.5.5, lightgbm 4.7.0, no torch, no data): 87 passed, 5 skipped, 2 expected failures |
| Runtime / RAM (re-measured) | 30 min 2.8 s on a busier machine (round 8: 1.5 s); 24-h peak 1.587 GB |
| Docs | closure report, consolidated ledger and registry, model card, README rewritten; stale files marked historical; round-4 erratum |
| Branch | `round9-closure` from `main` 8b3dd34; pushed to `origin/round9-closure` (head = the commit adding this table; checked with `git ls-remote`); merged into `main` (fast-forward) and pushed on 2026-12-21 at the owner's request |
| Deployment | not deployed (owner task) |

---

# Release Status — 2026-12-20 (round 8)

| Item | Status |
|---|---|
| Deployed model | S2 unchanged; `models/` identical to `main` 85fca19, hashes in `benchmarks/r8_pick.json` |
| Serving code | beat output byte-identical to `main` on all demos (plain, with gaps, with flat parts); detections identical on all DS1 records. Changed: one warning text, one caption, short-input guard, less memory. An optional validity gate exists in the code; the app does not use it |
| Tests | dev environment: 90 passed, 1 skipped, 3 strict expected failures. Fresh clone with clean venv (numpy 2.5.5, lightgbm 4.7.0, no torch) at 5680b10: 87 passed, 5 skipped, 2 expected failures |
| Reproducibility | gate limits and the G3 seed-0 model refit identically from the cached measurements; same input gives the same output twice |
| Runtime / RAM | 30 min 1.5 s; 24-h peak 1.59 GB (limit 2 GB) |
| Data | no data files, no secrets in the diff to `main`; L8 raw counts per recording are committed |
| Branch | `round8`, 85fca19 plus this round; pushed to `origin/round8`; merged into `main` (fast-forward) and pushed on 2026-12-21 at the owner's request |
| Deployment | not deployed (owner task) |

---

# Release Status — 2026-12-20 (round 7)

| Item | Status |
|---|---|
| Deployed model | S2 unchanged; files byte-identical to the round-5 release 165489f |
| Serving code | one added function (`features.side_features`), not called; output bit-identical to `main` 44236f3 on all demos |
| Tests | 75 passed, 1 skipped (dev environment); fresh clone with clean venv at 2d4ede5: all pass, 3 skipped |
| Refit | model file byte-identical (lightgbm 4.6.0); predictions identical (4.7.0) |
| Runtime / RAM | 30-min 1.95 s under load; 24-h peak 1.84 GB (limit 2 GB) |
| Branch | `round7`, pushed to `origin/round7` on 2026-12-20 (diff checked: no data files, no secrets, models unchanged); fast-forwarded into `main` on 2026-12-20 with the owner's approval |
| Deployment | not deployed (owner task) |

---

# Release Status — 2026-12-18 (round 5)

## Round 6 (2026-12-19)
| Item | Status |
|---|---|
| Deployed model | S2 unchanged (no candidate passed); files byte-identical to round-5 release 165489f |
| Branch | `round6` fast-forwarded into `main` on 2026-12-20 with the owner's approval |
| Tests | 67 passed / 1 skipped (dev env); fresh clone + clean serving venv 65 passed / 3 skipped |
| Parity | round-6 code output bit-identical to round 5 on all demos; clean venv: labels/review identical, probabilities within 6.5e-8 |
| Runtime / RAM | 30-min 1.27 s; 24-h peak 1.84 GB (limit 2 GB) |
| Deployment | not deployed (owner task) |


| Check | Result |
|---|---|
| Tests | 56 passed, 1 skipped (main env) |
| Clean training venv (fresh clone 5b28f2a) | S2 LightGBM reproduced exactly (max \|Δp\| 0.0) |
| Serving | parity asserted in train_final_r5.py; 30-min 1.46 s; 24-h peak RAM 1.81 GB; corrupted inputs ok; deterministic (`results/verify_r5.json`) |
| Deployed artifact | S2 (`models/lgbm.txt`, `predictor.json` meta round 5); round 3 archived byte-identical in `models/round3/` |
| App | Results page shows the round-5 SHDB-AF table; checked in a local preview |
| Data | No L5 data in git; only reservation, manifest, checksum and aggregate result JSONs |
| Push | 1457d11..a40723e pushed to origin/main (remote verified: arnav-156/RhythmCheck-ECG-heartbeat-triage; diff checked: no dataset files or secrets; models/round3/ is the intended archive) |
| Live deployment | Not done — owner task (BLOCKERS.md) |

---

# Release Status — 2026-12-18 (round 4)

| Check | Result |
|---|---|
| Tests | 53 passed (main env) |
| Clean serving venv (fresh clone 8fb4345, no torch) | 25 passed / 1 skipped; predictions bit-identical to dev env |
| Clean training venv | Shipped LightGBM reproduced exactly (max \|Δp\| 0.0) |
| Deployed artifact | Unchanged since round 3 (SHA-256 in INDEPENDENT_TEST_REPORT_R4.md) = the evaluated one |
| Data | No L4/NH/ltdb data in git; only aggregate manifests, checksums and result JSONs |
| Push | 42e2140..63a3a50 pushed to origin/main (remote verified: arnav-156/RhythmCheck-ECG-heartbeat-triage; no data or secrets in diff) |
| Live deployment | Not done — owner task (BLOCKERS.md) |

---

# Release Status — 2026-12-17 (round 3)

| Check | Result |
|---|---|
| Tests | 49 passed (main env: numpy 2.3.4, lightgbm 4.6, streamlit 1.54) |
| Clean serving venv (numpy 2.5.5, lightgbm 4.7, streamlit 1.68, no torch) | round-3 model loads; 30-min record 1.2 s; AppTest 0 exceptions; torch not imported |
| Clean training venv (torch 2.16) | 41 tests passed before the round-3 changes. A CNN fold is not bit-identical across torch versions (argmax agreement 96.7 %); `requirements-train.txt` pins guidance. The round-3 CNN was not retrained (round-2 weights reused) |
| Streamlit API | `use_container_width` → `width="stretch"`; requires streamlit ≥ 1.54 |
| Model artefacts | models/lgbm.txt 3.6 MB (LF), cnn.npz 134 KB, af_lgbm.txt, predictor.json; round2/ and round1/ archived |
| Serving parity | asserted in `scripts/train_final_r3.py` (served context features = training columns; probabilities equal) |
| Secrets | scan before push (see the push record in SESSION_HANDOFF) |
| Data redistribution | No database files in git. edb/ltafdb ODC-By 1.0; only aggregate manifests and checksums committed |
| Deployment | NOT DONE: needs the author's Streamlit login |

---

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
