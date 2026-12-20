# Round 8 experiment ledger (append-only; every run is recorded, including failures)

- Protocol and rule: `project_memory/ROUND8_PROTOCOL.md`, frozen in 62bb89b; amendments in its section 10, each dated.
- Rule as code: `scripts/select_r8.py`, committed in c88c9b1 before any end-to-end result. Output: `results/r8/selection.json`.
- Per-patient counts: `results/r8/dev_*.json`. Development data only (CORE, NH, LONG, AFDB).

| # | ID | Question | Change (single variable) | Result | Decision |
|---|---|---|---|---|---|
| 0 | audit | why are dead stretches classified | none; 22 DS1 records with a 3-min failure injected | whole-recording electrode noise: 4,483 V/h and no warning in 22 of 22 records; low white noise 2,138 V/h, no warning in 18 of 22. The detector rescales its threshold to whatever is left; every signal check is relative to the whole recording or only warns | supports a local validity check |
| 1 | Track B count | is there enough AF data with beat labels | none; labels only | 1,000 unused Icentia11k patients: 59 with AF, 3,596 boundaries, but **5** S beats within 10 beats of a boundary (2 patients; needed 100 from 10) | **Track B not started** |
| 2 | E0 | hide classes after S2, or remove events before feature extraction | order only; 70 % of each DS1 recording dead, true mask | V recall in the readable part: intact 0.954; S2 and hide-after 0.68 to 0.78; remove-before **0.950**. N recall 0.00 to 0.04 against 0.961 | remove-before |
| 3 | G1 dead | is "small and shapeless" enough | two limits fitted on CORE | injected V/h 67 % of S2, electrode residue unchanged (99.5 %); natural dead time found 77 %; NH N2 non-V-label V calls −17 % | **rejected** (D1, D2) |
| 4 | G2 rules | add fixed limits for unreadable signal | three limits | injected V/h 54 % of S2; natural dead time 92 %; NH Clean V beats hidden **9.5 %**, V recall lower bound −0.14; 9 patients lose over 0.10 | **rejected** (D1, D2, D4, D5, D8, D9) |
| 5 | G3 learned | replace the limits by a small model | 11 measurements, LightGBM, out of fold, seeds 0–2 | injected V/h **20 %** of S2 and confident N 9 %; electrode residue 66 %, every other kind 12 % or less; natural dead time found **99 %**, low-voltage ECG wrongly marked 0.2 %; NH N2 non-V-label V calls **−44 %**; but NH N1 V beats hidden **4.5 %** (limit 3 %) and review +1.3 points (limit 1) | **rejected** (D1, D4, D9) |
| 6 | selection | frozen rule | none | 0 of 3 pass | **S2 stays deployed** |
| 7 | L8 | describe S2 on new people | none | see `experiments/INDEPENDENT_TEST_REPORT_R8.md` | description only |

**Track C (sustained S):** not pursued. No new hypothesis beyond the rejected ones.

**LONG (7 patients):** run last, after the decision was already fixed by the other sets. No candidate fails on it: genuine beats hidden at
most 0.4 % (G2) and under 0.01 % (G1, G3), V recall change at most 0.003.

**Mistakes found and fixed on the way**
- `download_r8.py` grouped LTSTDB subjects by digits 1–3 instead of 2–4 and would have kept 10 subjects instead of 80.
  Found before any label was read.
- The first edb overlap test failed its own positive control (amendment A-OVL).
- The flat-signal warning told users that beats in a flat stretch "are missing". Beats are often invented there. Text corrected;
  beat output is unchanged.
