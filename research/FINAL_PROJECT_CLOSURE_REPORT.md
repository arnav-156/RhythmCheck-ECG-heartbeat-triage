# RhythmCheck: final project closure report (round 9 audit, 2026-12-21)

Branch `round9-closure`, started from `main` at `8b3dd34` (the round-8 head). This round trained nothing, ran no
benchmark and changed no threshold. It checked, reconciled and documented.

## 1. Executive summary
RhythmCheck is a single-lead ECG beat-triage prototype: it detects beats, gives each an AAMI class (N, S, V, F, Q) and
flags beats for human review. Over eight research rounds it was tested once each on thirteen external sets reserved in
advance. The deployed model, S2, was accepted in round 5; three later rounds (11 candidates in total) produced nothing
that passed their frozen selection rules.

What the evidence supports: V recall of 80–93 % at annotated beat positions on four new populations (INCART, European
ST-T, VitalDB, Icentia11k) and 88 % end to end on a fifth (Long-Term ST), and
software is reproducible, fast and deterministic. What it does not support: reliable classification on unseen
patients in general. S recall ranges from 23 % to 95 % across populations, about a quarter of beats in atrial
fibrillation are called S, and with the app's own detector V calls on noise, short hand-held recordings and
disconnected electrodes reach hundreds per hour.

## 2. Final verdict
**RhythmCheck has not demonstrated reliable general-purpose N/S/V arrhythmia classification on unseen patients.**
It is preserved as an engineered research prototype. It is not clinically ready.

## 3. Objective and scope
Original brief (Nexora screening problem B5): a working ECG triage demo with honest evaluation that avoids the
"patient leakage" trap. The project grew into a sequence of pre-registered rounds: reserve a new test set, freeze a
selection rule, run candidates on development data only, freeze, then run the reserved set once. Scope never included
rhythm diagnosis, 12-lead interpretation or clinical validation.

## 4. Research history
Full per-round entries: `project_memory/RESEARCH_LEDGER_R1_R8.md`. In one line each:

| Round | Question | Outcome | Model after the round |
|---|---|---|---|
| 1 | patient-independent beat classifier | random split S recall 0.95 vs patient split 0.11 (the trap); DS2 S recall 20.8 % | round 1 |
| 2 | more development data, rhythm context | INCART S 95.2 %, DS2 S 23.4 % | round 2 |
| 3 | context features, calibration | edb S 80.0 %, V 93.0 %; ltafdb V 72.2 %, AF false S 30.3 % | round 3 |
| 4 | AF false S, noise, fiducials, calibration | 8 candidates rejected; VitalDB S outside AF 47.9 % | round 3 (unchanged) |
| 5 | atrial-organisation and P-region features | **S2 accepted** (+0.0056 DEV); SHDB-AF AF false S 24.7 % | **S2** |
| 6 | prematurity, template, noise, fiducial gap | 4 rejected; Icentia S 85.0 %, V 80.7 %; 480 false V/h end to end | S2 |
| 7 | noisy events, AF transitions | 4 rejected; all 3 external targets missed | S2 |
| 8 | invalid signal and electrode-off gating | 3 gates rejected; Long-Term ST V 88.0 %; CinC 2017 345 V/h | S2 |
| 9 | closure audit (this report) | no experiment | S2 |

**Eight research rounds were completed, and no candidate in rounds 6–8 replaced S2.**

## 5. Final model identity
| Item | Verified value |
|---|---|
| Model | S2, round 5; `models/predictor.json` meta round 5, configs `S2_pdev (A2_lgbm_all_ctxrr + ATR + PDEV)` and `C2_cnn_rhythmaf_pool` |
| Configuration | ensemble, feature set `all_rhythm_af`, context on, blocks ATR + PDEV, AF model on, τ 0.95, vector scaling (T 0.783 recorded) |
| `lgbm.txt` | `016ad3ee2940d1221d1dcdfd3eef60c9e896b1e6da669ca6ae0feb6217637359` |
| `cnn.npz` | `64e403aba8a019b011b2a2ba120331fd7141f4bc3dd6316ae2917be287875885` (unchanged since round 2) |
| `af_lgbm.txt` | `58fa5ecf13f4c83c6133c2c053c1a5f6f6b523090967903ed22e1de97531c21f` (unchanged since round 2) |
| `predictor.json` | `dc8d48174ea256777bb4bb80c7719b7712c4e4b1b7ff27e045b528ae37fffd97` |
| Byte-identical to frozen version | yes: `git diff 5b28f2a -- models/{lgbm.txt,cnn.npz,af_lgbm.txt,predictor.json}` is empty, and hashes equal `benchmarks/r8_pick.json` |
| Application loading path | `app.py` loads `Predictor.load(ROOT / "models")` and calls `analyze(..., af_gate=...)` with no validity gate |
| Experimental components | `rhythmcheck/validity.py` (round-8 gate, rejected; model files only under `results/r8/gate_g3_rejected/`); `rhythmcheck/events.py` (round-7 validator, rejected). Neither is reachable from the app |
| Archives | `models/round1`, `round2`, `round3` (round-3 predictor hash prefix c1295f1c, as recorded in round 4) |
| Training provenance | DS1 + svdb (100 patients), `scripts/train_final_r5.py`; clean-environment refit reproduced the LightGBM (section 11) |
| Inference behaviour | unchanged: demo outputs (1,532 beats, three variants per demo) full hash `8bb91709…` and decisions hash `b3b3a47a…` in the round-8 environment; DS1 detections (51,676) hash `2c01c79b…`; all equal to the round-8 values |

Machine check: `python -m scripts.verify_closure_r9` → `results/r9/closure_checks.json` (all checks true).

## 6. Dataset and benchmark registry
Consolidated table with versions, roles, consumption, label inspection and exclusions: `project_memory/BENCHMARK_REGISTRY.md`
(top section). BUT QDB was reserved in round 8 and remains **sealed**: no annotation value was read and no model ran on it.

## 7. Consolidated results
REF = classifier at reference beat positions. E2E = app's own detector. Intervals 95 %, patients resampled unless noted.

| Round | Set | Model | Mode | S recall | V recall | AF beats called S | Other |
|---|---|---|---|---|---|---|---|
| 2 | INCART (32) | round 2 | REF | 95.2 % | 89.3 % | — | S precision 27.7 % |
| 2 | DS2 (22, inspected) | round 2 | REF | 23.4 % | 95.7 % | — | ECE 0.076 |
| 3 | edb (79) | round 3 | REF | 80.0 (70.9–92.1) | 93.0 (85.3–97.4) | — | S precision 8.7 % |
| 3 | ltafdb (84 rec.) | round 3 | REF | 88.9 % | 72.2 % | 30.3 % | records resampled |
| 4 | VitalDB (473) | round 3 | REF | 47.9 (35.9–61.5) outside AF | 91.2 (87.3–95.0) | 36.6 % | capture 75.5 % |
| 5 | SHDB-AF (93) | S2 | REF | NM (rhythm labels) | NM | 24.7 % | no interval (disclosed) |
| 6 | Icentia11k (800) | S2 | REF | 85.0 (75.3–92.6) outside AF | 80.7 (73.8–86.6) | 25.6 (22.4–28.6) | capture 98.9 %, dECE 0.020 |
| 6 | Icentia11k | S2 | E2E | 83.1 % | 79.3 % | — | 480 false V/h vs 21 true V/h |
| 6 | CPSC 2021 (105) | S2 | REF | — | — | 29.5 (26.2–32.7) | |
| 7 | CPSC 2020 (10) | S2 | E2E | NM (S positions only) | 91.5 (58.3–97.2) | — | 216 V/h not on a V label |
| 7 | IRIDIA-AF (60) | S2 | REF | — | — | 25.5 (21.9–29.5); 63.3 near boundary | |
| 7 | nsrdb (18) | S2 | E2E | — | — | — | 5.4 V/h labelled time; 65.6 V/h all time |
| 8 | Long-Term ST (69) | S2 | E2E | 90.4 (80.6–96.3) | 88.0 (82.7–94.0) | — | V precision 30.3 %; 95.6 V/h not on a V label |
| 8 | CinC 2017 (8,528 rec.) | S2 | E2E | NM | NM | — | 345 V/h in normal recordings (recordings resampled) |

Cautions on reading this table:
- REF and E2E answer different questions. Only E2E describes what a user sees.
- "V calls not on a V label per recorded hour" includes unlabelled time and is not the same as confirmed false V.
- Rounds 2–4 rows are predecessor models, not S2. Round-8 rows are descriptive: no candidate was compared on them.
- Development cross-validation results are not listed here; they are in the ledger and are not external evidence.

## 8. Scientific findings
### A. Ventricular classification
- **Support:** V recall at reference positions 80–93 % on edb, VitalDB, Icentia11k and (E2E) Long-Term ST, with lower
  bounds 74–87 % on the larger sets.
- **Challenges:** small sets give wide intervals (CPSC 2020 58–97 %; nsrdb V recall from 5 patients is not meaningful).
  ltafdb V recall was 72 % with 27 of 81 records below 50 %. On VitalDB 6 of 162 subjects with ≥ 10 V had recall < 0.5.
- **False V:** V precision is low end to end (Icentia 6.6 %, Long-Term ST 30.3 %). False V calls concentrate in a few
  people (82 % from 8 of 69 on Long-Term ST) and in noise.
- **Conclusion:** V detection works on many clean recordings, but its precision end to end is not adequate for
  unattended use and the patient-level spread is large.

### B. Supraventricular classification
- S recall depends strongly on the population: 23 % (DS2), 48 % (VitalDB, outside AF), 80–95 % (edb, INCART,
  Icentia, Long-Term ST). S precision is low wherever S is rare (8.7 % on edb).
- Sustained or non-premature S (record 232, svdb 865) was never recovered; development recall on high-S patients
  stayed about 0.34 for every approach.
- AF false S: 24.7–36.6 % on six sets for the round-3 model or S2; 63 % within 10 beats of an AF boundary. Target
  ≤ 20 % was never met.
- AF transitions: S2 makes most of its AF errors near boundaries, but round 8 found only 5 usable S beats near AF
  boundaries in 1,000 new Icentia patients. Correcting this with training data is not possible with the data at hand;
  the development set has AF in only 2 of 100 records.

### C. Signal validity
- The system cannot identify electrode-off signal. Its detector finds events in residual noise and S2 calls about 40 %
  of them V (nsrdb).
- The best gate (G3) found 99 % of natural dead time but separated dead signal from genuine low-amplitude ECG poorly:
  readable beats exist at 5–14 % of normal size, and G3 hid 4.5 % of real V in moderate noise.
- Invalid signal contaminates adjacent readable segments: with 70 % dead signal, V recall in the readable rest fell
  from 0.954 to 0.68–0.78 (development, injected). Removing dead events before feature extraction restored 0.950
  (perfect mask: an upper bound).
- The app does **not** suppress predictions in invalid regions. It warns about flat stretches and states the limitation.
- The round-8 gate is rejected research code, not deployed. Its independent accuracy was never measured (BUT QDB sealed).

### D. Noise robustness
- Muscle artefact at 0–6 dB makes the detector invent beats (round 1: detector precision 84 % at 0 dB) and V precision falls.
- On Icentia11k about 90 % of the 480 false V calls per hour came from extra detections and Q-labelled stretches; 48
  per hour were on real N/S beats.
- Event validation (round 7) cut false V by 13–16 % on development data with no recall loss, short of the 20 % required.
  Noise augmentation (round 6) lost V recall and S precision. Signal-quality routing (round 4) did not pass either.
- Unknown: how false V behaves on devices and populations not tested, and whether a split "no electrode" versus
  "noisy" decision would work (untested hypothesis).

### E. Generalisation
- Established: V recall at reference positions holds across several independent populations; the review flag catches
  most abnormal beats on Icentia11k (98.9 %) and edb (98.8 %), but only 75.5 % on VitalDB.
- Development-only: every candidate's gain (including S2's +0.0056) and every round-8 gate result.
- Wide intervals: CPSC 2020 (10 people), nsrdb V recall, edb S recall (70.9–92.1).
- Incomplete annotations: CPSC 2020 (no N labels), CinC 2017 (no beat labels), SHDB-AF and CPSC 2021 (rhythm only),
  ltafdb (semi-automatic, subject count unknown), Icentia11k (24 % Q), nsrdb (long unlabelled stretches).

### F. Overall
RhythmCheck has not shown reliable general-purpose N/S/V classification on unseen patients. The evidence supports a
narrower statement: on clean recordings at annotated positions it finds most V beats and, outside AF, most S beats in
several populations, with low precision and large differences between people.

## 9. Failed approaches and why
| Approach | Rounds | Why it failed |
|---|---|---|
| P-wave features alone | 3 | f-waves look like abnormal P waves: AF false S rose |
| GRU, hierarchical classifier | 3 | lost V or high-S recall |
| AF reweighting with Noise Holter rows | 4, 5 | cut AF false S but broke svdb S recall |
| Hard or conditional AF gating, AF calibration, label-shift EM | 2, 4 | lost real S; EM collapsed onto F or Q |
| Canonical fiducial, detector-position training | 4, 5, 6 | broke V recall constraints |
| Noise extras as Q, noise augmentation, SQI routing | 4, 5, 6 | lost V recall |
| Local dispersion, slow-beat template | 6 | redundant inside S2 / no high-S gain |
| Event validator (flag, gate) | 7 | real but too small an effect (−13 to −16 %, rule −20 %) |
| One-sided AF context | 7 | no effect near AF boundaries; development set has almost no AF |
| Validity gates G1–G3 | 8 | missed electrode residue or hid real V; "no electrode" and "noisy" were one decision |

## 10. Engineering achievements
- Fixed outer pipeline served with NumPy/SciPy/LightGBM only; CNN runs in NumPy without torch.
- Missing-data policy (round 6): gaps interpolated, adjacent beats always flagged, > 5 % missing rejected.
- Empty and one-sample input handled (round 8). 24-h peak memory 1.84 → 1.59 GB with identical output (round 8).
- Every benchmark: checksum reservation, label-free detector validity check, single run, raw per-record outputs saved.
- Tests encode protocol claims and known failures (strict expected failures for the electrode-off defect).

## 11. Reproducibility evidence (closure run, 2026-12-21)
| Check | Result |
|---|---|
| Test suite (dev environment, two parallel halves) | 90 passed, 1 skipped (round-3 pick test: deployed model is round 5, by design), 3 expected failures (known electrode-off defect, strict), 0 unexpected failures |
| Test suite, fresh clone + clean serving environment (`requirements.txt` only, no torch, no datasets; numpy 2.5.5, scipy 1.18.1, lightgbm 4.7.0, pandas 3.1.2) | 87 passed, 5 skipped (torch ×2, round-3 pick test, noise-stress data ×2), 2 expected failures (the third needs the noise-stress data), 0 unexpected failures |
| Identity check in the clean environment | all checks pass (`results/r9/closure_checks_clean_env.json`); DS1 detection hash not measurable without data |
| Cross-environment output | beat positions, classes, review flags and reasons identical; shown probabilities differ by at most 7.7 × 10⁻⁸ between library versions, so the full-precision hash is environment-specific and the check compares decisions |
| Model hashes, app path, demo output hash, DS1 detection hash | all equal to the round-8 record (`results/r9/closure_checks.json`) |
| Determinism | demo outputs identical on two runs; `engineering_r8 part repeat` identical |
| Bad inputs | all-NaN, zeros, one sample, empty → 0 beats with a message; inf run and ×1e9 scale → normal beat counts, no crash |
| 30-min recording | 2.77–2.88 s now (1.52 s in round 8; this machine was busier); limit 10 s |
| 24-h recording, peak memory | 1.587 GB (round 8: 1.59 GB); 143 s now vs 73 s in round 8 |
| Training reproducibility (not re-run at closure) | S2 LightGBM refit byte-identical with lightgbm 4.6.0 and prediction-identical with 4.7.0 (`results/r7/verify_refit.json`); round-8 G3 refit identical; CNN not bit-reproducible across torch versions, weights frozen since round 2 |

## 12. Known limitations
Sustained and non-premature S; S in AF; F and Q classes; lead placements other than MLII/II; short recordings;
paced rhythms and children not represented; noise-driven false V; electrode-off; calibration worse in AF;
model can be confidently wrong for a whole patient. Details: `MODEL_CARD.md` sections 13–17.

## 13. Application limitations
- No validity gate: classes are shown in flat, noisy or electrode-off stretches. A visible notice now says not to rely
  on them and that a warning is no guarantee that such beats were removed.
- App input is limited to 30 min; the 24-h figures are for the library.
- Closure changes (wording only, no inference change): model identity line, class meanings, stronger electrode-off
  notice, a round-7 results table that was missing from the Results page, a closure summary, and a relabelled round-8
  row ("V calls not on a labelled V beat" instead of "false V calls").

## 14. Scientific readiness
| Area | Status |
|---|---|
| Engineering | **Good.** Deterministic, reproducible, tested, efficient; one known open defect class (electrode-off) documented and covered by expected-failure tests |
| Scientific | **Not supported** for general N/S/V classification on unseen patients; partially supported for V at reference positions |
| Application | **Adequate for a research demo.** States its limitations; does not hide invalid-signal predictions automatically |
| Clinical readiness | **None.** No clinical validation, no governance, no regulatory pathway |

## 15. Final model decision
Keep S2 as the app's model, unchanged. The app remains a research demonstration that runs locally
(`streamlit run app.py`); there is no hosted version.

## 16. Repository and Git audit
- **Verified at start of round 9:** `main` = `round8` = `origin/main` = `origin/round8` = `8b3dd34`; `round6` `e12d54a`,
  `round7` `29a6839` (local = remote); no tags; tree clean. `round6`, `round7`, `round8` and `85fca19` are ancestors of `main`.
- **Correction to the round-8 hand-over text:** it said `main` was untouched at `85fca19` and `round8` at `fc51127`.
  That was true when written; afterwards the owner asked for the merge, and `round8` was fast-forwarded into `main`
  with one extra commit (`8b3dd34`, recording the merge). This is legitimate and recorded in `RELEASE_STATUS.md`.
- **This round:** branch `round9-closure` from `8b3dd34`; closure commits only; pushed to `origin/round9-closure`
  (hash recorded in `project_memory/RELEASE_STATUS.md`). The audit itself did not change `main`; afterwards, at the owner's request, `round9-closure` was fast-forwarded into `main` and pushed.
- **Cleanup audit:**
  - No tracked file was deleted. Every script without a textual reference produced committed results (provenance).
  - Stale state file `RESEARCH_FINDINGS.md` was marked as a historical snapshot. At the owner's request (2026-12-21),
    the AI-session files `CURRENT_STATE.md`, `SESSION_HANDOFF.md`, `NEXT_ACTIONS.md`, `BLOCKERS.md` and the local
    tool configuration `.claude/launch.json` were then removed (still in git history), together with all hosting
    instructions and the AI-use disclosure draft in the README.
  - Long per-round README text was moved verbatim to `research/README_ROUND_HISTORY.md`.
  - Not in git, by design (size or licence): raw per-beat out-of-fold and benchmark predictions (`results/oof*`,
    `results/r6/final_l6_records`, `results/r7/final_l7_records`, about 2.9 GB), run logs, datasets (`data/`).
    They exist on the original machine only; summaries and per-record counts derived from them are committed.
- **Errata added:** `project_memory/ROUND4_PROTOCOL.md` cites `experiments/EXPERIMENT_REPORT_R4.md`, which was never
  written; a dated note points to where the round-4 commands are.

## 17. Adversarial audit
| # | Issue | Evidence | Changes the conclusion? | Resolution |
|---|---|---|---|---|
| 1 | DS2 is not a clean holdout: inspected 3 times; a round-1 detector fix was prompted by a DS2 record | `KNOWN_FAILURES.md` #3, registry | no (DS2 S recall is poor anyway) | disclosed; DS2 not used as independent evidence in the verdict |
| 2 | svdb changed role from external test (round 1) to development (round 2) | `planning/DECISION_LOG.md` | no | logged before round 2; round-1 svdb result not compared with later rounds |
| 3 | VitalDB was run twice | `INDEPENDENT_TEST_REPORT_R4.md` | no | run 1 invalid (timebase); fix used only beat times and metadata; model fixed throughout; invalid numbers kept |
| 4 | Round-7 D7 first run invalid | `EXPERIMENT_LEDGER_R7.md` row 4a | no | corrected run recorded; rejection stands for another reason |
| 5 | Round-6 C7 NH S-precision check was vacuous | `EXPERIMENT_LEDGER_R6.md` | no | it could only have passed a candidate; none was accepted |
| 6 | AF3b weight was the opposite of its hypothesis | D-AF3b, round-5 ledger | no | run as frozen, rejected |
| 7 | SHDB-AF intervals pre-declared but not computed | D-CI, round 5 | no (point estimate already misses the target) | disclosed; benchmark not re-run |
| 8 | ltafdb subject count unknown; CinC 2017 people unidentified | registry | intervals may be too narrow | stated next to each result |
| 9 | Patient overlap between sets | ltstdb–edb test excluded 11 subjects; other pairs untested | unlikely to matter (different institutions); not verified | stated in registry |
| 10 | CPSC 2020 per-record counts seen before reservation | `DATASET_RESERVATION_R7.md` | no (no model output was seen) | disclosed |
| 11 | Incompatible denominators: labelled-time vs all-time false V; combined 480/h | nsrdb 5.4 vs 65.6; R6 post-hoc split | changes how bad noise looks, not the verdict | both denominators reported; round-8 rates split by cause |
| 12 | Annotation mapping differences (VitalDB S in AF → N; NH `A` excluded) | A-L4MAP, A-NH | no | declared before the runs; published-label results also reported for VitalDB |
| 13 | Evaluated vs deployed pipeline: rounds 2–6 headline numbers are at reference positions | reports | yes, if read as app performance | REF/E2E marked in every table; E2E numbers are worse |
| 14 | Patient-specific concentration | Long-Term ST 82 % from 8 people; CPSC 2020 one patient 42.7 % | yes for averages | per-patient spread reported |
| 15 | Post-hoc changes | round-8 amendments A-L8 (1-h blocks, BUT QDB sealed) after the development outcome | no (made before any benchmark class label was read; no threshold changed) | dated in `ROUND8_PROTOCOL.md` |
| 16 | Artifact mismatch between docs and served model | closure check | no | hashes, path and outputs verified |
| 17 | Stale documents contradicting the final state | `CURRENT_STATE.md` (round 5), `SESSION_HANDOFF.md` (round 4) | no | marked historical, later removed at the owner's request |
| 18 | Missing report cited by a protocol | `EXPERIMENT_REPORT_R4.md` | no | erratum |
| 19 | Clinical claims | README, app, model card | no | disclaimers; "confidence is a model score" added in the app |
| 20 | Raw predictions not in the public repository | `.gitignore` | limits outside audit of per-beat results | stated (section 16); scripts regenerate them from public data |

## 18. Outstanding risks
- A reader may take reference-position results as app performance.
- Users may trust classes in electrode-off or noisy stretches despite the notice.
- Raw predictions live on one machine; if lost, they must be regenerated by re-running the scripts.

## 19. Formal closure checklist
1. No new model was trained in round 9.
2. No benchmark was run or used for model selection in round 9.
3. S2 is unchanged (byte-identical to `5b28f2a`).
4. No experimental candidate entered the application (`app_passes_no_validity_gate: true`).
5. Historical evidence is preserved: no report, ledger, protocol, manifest, result or model was deleted or rewritten;
   corrections are added as dated notes.
6. Documentation was reconciled: README, model card, registry, ledger, project state and app wording agree with this report.
7. Tests and reproducibility checks: section 11 and section 16.
8. Repository cleanup: audited; nothing tracked needed deletion; see section 16.
9. Branch and commit: `round9-closure` (see `RELEASE_STATUS.md` for the final hash).
10. Remote push: see `RELEASE_STATUS.md`.

## 20. Closure declaration
"RhythmCheck's current research programme is formally closed after eight research rounds and one final scientific and engineering audit. No candidate demonstrated sufficient evidence to replace S2 under the established selection requirements. The project is preserved as an engineered ECG beat-triage research prototype with documented external evaluation, reproducibility evidence and unresolved scientific limitations. Further development requires a genuinely new research question, appropriate new evidence and a separately justified research programme."

No round 10 is planned or scheduled.
