# Task Ledger (round 2)

Status: OPEN / DONE / REJECTED / BLOCKED. Round-1 history: `project_memory/EXPERIMENT_LEDGER.md`, `planning/DECISION_LOG.md`.

| ID | Problem | Evidence | Root-cause hypothesis | Proposed solution | Pri | Deps | Acceptance | Status |
|---|---|---|---|---|---|---|---|---|
| T1 | DS2 S recall 0.208 (target 0.759) | results/ds2_eval.json; 232 holds 75 % of DS2 S | Training coverage: no S-dominant or SVT-run patient in DS1. Record-relative RR inverts when S is the majority | Train on DS1 ∪ svdb (H1); upper-quantile rhythm features (H2); absolute rate (H4) | 1 | T4 | Dev-CV S_se up on both strata and on the high-S stratum; then INCART/DS2 once | PARTIAL: INCART 95.2 % PASS, DS2 23.4 % FAIL (232); high-S dev 26 → 34 % |
| T2 | False S alarms in AF (S +P 0.10 on DS2) | 70 % of FPs from 5 AF/flutter records | Model has no notion of the AF rhythm state (2 AF patients in DS1) | RR-only AF model trained on afdb (independent) → p_af feature (H3) | 1 | T5 | Dev AF-stratum S false rate down, no S_se loss on high-S patients | FAILED as default (soft feature ~no effect; hard gate costs 11 % of S) → opt-in toggle + warning |
| T3 | Review capture 0.72 (target 0.90) | DS1-OOF 0.946 at τ = 0.30 but DS2 0.72 (S 0.28) | Driven by S detection, not τ | Follows from T1. Report capture-vs-review curve | 1 | T1 | Dev capture ≥ 0.90 at review ≤ 25 %; final benchmark reported honestly | PARTIAL: INCART 98.5 % @ 23 %; DS2 76.3 % @ 29 % |
| T4 | Development data limited to 22 patients | DS1 only | — | Dev pool = DS1 ∪ svdb (100 patients); svdb reclassified from external test to dev (logged) | 1 | — | Cache built, strata defined | DONE |
| T5 | No independent AF training data | — | — | afdb RR + rhythm labels (no signals) | 1 | — | afdb CV AUC, DS1 AUC reported | DONE (v2 AUC afdb 0.972, DS1 0.960) |
| T6 | DS2 and svdb both inspected → no clean benchmark | DECISION_LOG | — | Reserve INCART before round-2 development | 1 | — | Logged before any experiment; no INCART stat until freeze | DONE |
| T7 | AF model v1 learnt "fast = AF" | p_af ≈ 1.0 in svdb 865 SVT run | Absolute RR in the inputs | v2: scale-free inputs only | 1 | T5 | SVT-run p_af < 0.2; DS1 AUC not worse | DONE (0.11; AUC 0.929 → 0.960) |
| T8 | CNN with more patients untested | round-1 CNN had best DS1 S_se | — | C1/C2 on pool, N subsampled 30 % | 2 | T4 | Selection rule | DONE (C2 in selected ensemble) |
| T9 | Impulse spikes add phantom beats, no warning | adversarial_probe.json | No artefact detector | Spike detector in the signal-quality index | 3 | — | Probe shows a warning | DONE (impulse_rate + test) |
| T10 | No WFDB-upload UI test | — | — | streamlit AppTest | 3 | — | Test passes | DONE (AppTest has no file_uploader: WFDB loader tested directly + headless app run) |
| T11 | Release: README/MODEL_CARD reflect round 1 only | — | — | Update after the final evaluation | 2 | T1–T3 | Every number traceable to a results file | DONE |
| T12 | Live deployment | needs the author's Streamlit login | — | Exact manual steps in README | 2 | — | URL in README | BLOCKED (author) |
| T13 | Windows CRLF checkout breaks LightGBM model loading | verification V16 | byte offsets in model text | newline-independent load, LF save, .gitattributes | 1 | — | regression test | DONE |
| T14 | Calibration regression (ECE 0.02 → 0.08 on DS2) | final_r2_ds2.json | T fit on mixed dev pool | dev-only recalibration study | 2 | new benchmark | ECE ≤ round 1 on dev strata | OPEN |
| T15 | F recall regression on DS2 | final_r2_ds2.json | F not in selection score | add F constraint | 3 | — | — | OPEN |

Experiments not to repeat (round 1, negative): LightGBM `all` unregularised for S (S_se 0.32); class
weight power 0/0.5 (worse S); CNN without record features (BMR 0.63); concurrent runners writing one
results file.
