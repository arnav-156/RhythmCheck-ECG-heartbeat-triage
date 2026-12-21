> **Closed (2026-12-21).** The programme ended after round 8 and the closure audit; no next round is planned. The list
> below is kept as the record of what a separately justified future programme could start from.

# Next round priorities (written at the end of round 8, 2026-12-20)

Evidence: `research/RESEARCH_REPORT_R8.md`, `research/ROUND8_CRITICAL_REVIEW.md`.

1. **Split the validity decision.** "No electrode" hides the class and removes the events before feature extraction; "noisy" only flags.
   - Fit amplitude and recurrence limits jointly. Electrode residue is the case to solve.
   - Judge it on BUT QDB (sealed) for dead and unusable time. A fresh beat-labelled set is needed for V recall: ltstdb is consumed.
2. **Short hand-held recordings.** 345 V calls per hour in normal CinC 2017 recordings, 29 % in the first or last 1.5 s. Needs other
   development data of that kind; CinC 2017 is consumed.
3. **AF with beat labels.** Nothing usable found yet: 5 S beats near boundaries in 1,000 patients. Do not start without data.
4. **Detector sensitivity for V.** 3.1 % of V beats are missed in clean CORE.

## Process rules learned
- Run every data check on its positive control before its result is used.
- Count subjects after a download against the published number.

## Owner tasks (still open)
- Streamlit Community Cloud deployment and the README link.
- Rewriting the AI-use disclosure.
- Emptying the Recycle Bin (about 9 GB from the round-5 cleanup).
- Deciding whether to merge `round8` into `main`.

---

# Next round priorities (written at the end of round 7, 2026-12-20)

Evidence: `research/ROUND7_CRITICAL_REVIEW.md`, `experiments/INDEPENDENT_TEST_REPORT_R7.md`.

## Ranked
1. **Lead-off check (no learning).**
   - **Why:** after the electrodes come off, S2 calls about 40 % of residual "beats" V: 65.6 against 5.4 false V/h on
     nsrdb. The noise index calls such stretches clean.
   - **How:** compare event amplitude with the recording's own QRS amplitude; mark events far below it as "no signal",
     flagged and never shown as a confident normal. Set the limit on CORE, NH and LONG.
   - **Guard:** real low-amplitude V beats must survive. nsrdb is consumed and cannot confirm it.
2. **Event validator with a threshold fixed on ambulatory noise.**
   - **Why:** −16 % at no recall cost; synthetic noise set the threshold too strictly.
   - **Condition:** the threshold comes from data other than the evaluation set, and the post-hoc value 0.10 is not used.
3. **Training data with AF and beat labels.**
   - **Why:** AF false-S is 25–30 % in four populations, mostly in *stable* AF. CORE has AF in 2 of 100 records.
   - **Do not** add further AF features to CORE. Count the usable training beats *before* planning a candidate.
4. **Detector sensitivity for V.** 3.1 % of V beats are missed in clean CORE; no classifier can recover them.
5. **An external V benchmark with many patients.** Ten patients cannot show a lower bound of 0.80.

## Process rules learned
- Every harness path that recomputes features must first return S2's own numbers with nothing changed.
- If an amendment removes time or beats, report the figure without it as well.
- `NOISE_LIMIT` strata are relative to the whole recording: check absolute amplitude too.

## Engineering
- 24-h peak memory is 1.84 GB against 2 GB.

## Owner tasks (still open)
- Streamlit Community Cloud deployment and the README link.
- Rewriting the AI-use disclosure.
- Emptying the Recycle Bin (about 9 GB from the round-5 cleanup).
- (Done 2026-12-20: `round7` merged into `main`.)
