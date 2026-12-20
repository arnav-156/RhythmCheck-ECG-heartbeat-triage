# Round 7 critical review

Written as a reviewer who wants to reject the findings. Sources: `project_memory/EXPERIMENT_LEDGER_R7.md`,
`results/r7/`, `benchmarks/r7_*.json`, `experiments/INDEPENDENT_TEST_REPORT_R7.md`.

## 1. Objections to the development findings

1. **"The false V numbers on NH are too low."** Correct, and it matters. NH `A` labels are excluded as unreliable
   (rule from round 4), and S2 makes **22,686 V calls on them**, about 650 per hour, more than on extra detections
   (14,322). The reported 699/h covers only labels that can be judged. If most `A` positions are artefact, the true
   burden is nearly twice as large. Neither candidate was judged on those calls.
2. **"Both Track A candidates nearly worked; the rule was too strict."** The 20 % margin is a judgement and was
   written down as one. The falls are statistically clear, and A7 passes every other rule. The honest reading is:
   *a real effect, too small for the bar set beforehand*. Lowering the bar now would make the rule meaningless.
3. **"The post-hoc curve shows it works at 0.10."** It shows what would have been chosen with knowledge of the answer.
   It must not be quoted as a result.
4. **"The validator was trained on synthetic noise."** Yes. nstdb electrode and muscle noise added to clean CORE
   does not match ambulatory noise: it removes 0.76 of extras at 12 dB on CORE, but only 0.26 of the V calls on
   extras on NH. This mismatch is the likeliest reason for the shortfall.
5. **"Track B could not have worked, and you could have known."** Largely true. CORE has AF in two records and 456
   beats near a boundary. That count takes a minute and was made *after* the runs. It should have been a condition
   for running the candidates. The result is weak evidence about the idea and strong evidence about the training
   data.
6. **"NH and LONG are no longer fresh."** They have guided rounds 4 to 7. Good numbers there are optimistic, and LONG
   has only 7 patients, so its intervals are rough.

## 2. Weaknesses in this round's process

1. **A harness bug produced a wrong rejection reason.** D7's first run failed A5 only because the temperature was not
   undone. It was found because one number was implausible, not because a test covered it. I had also already drafted
   a physiological-sounding explanation for the false effect. Lesson: every re-extraction path needs a "change
   nothing, get S2 back" check *before* its result is read. A test now does this.
2. **Scrutiny was uneven.** The bug was looked for because a result looked odd. A bug that gave a plausible value
   could still be there. The checks that limit this: the S2 baseline equals rounds 5 and 6 exactly, and the code
   output equals `main` bit for bit.
3. **The rule's code came after the first validator output.** `rule_r7.py` was committed (cdc2e68) before any NH,
   LONG or AFDB candidate result, but the validator's CORE output for seed 0 had been printed. The criteria
   themselves were frozen earlier, in 6ce02b2.
4. **Two protocol amendments after the gate.** The unlabelled nsrdb stretches and the noise strata were defined after
   label positions had been seen. No model output existed. The all-hours rate is reported next to the amended one.
5. **CPSC 2020 was not chosen blind** (published label counts were known), and its licence is not stated.
6. **A7 is scored in its own favour on precision.** Turning V into Q removes a false V but leaves the beat in the
   review list. The reviewer's workload does not fall at all (0.517 before and after). The gain is a better label,
   not less work.

## 3. Was anything tested that should not have been?
- No consumed benchmark was used for selection or for a new test.
- No candidate saw L7. No candidate was run twice with other settings; D7 was re-run once with the same settings
  after the bug.
- No margin changed after results.

## 4. Objections to the external result
1. **"V recall 0.915 looks like an improvement over round 6."** It is not comparable and not established. Ten patients,
   two of whom hold 80 % of the V beats, give an interval from 0.583 to 0.972. One of the six patients with at least
   20 V beats has recall 0.427.
2. **"You amended the protocol and the false alarms fell from 66 to 5 per hour."** The amendment came before the run and
   its reason (no labels, so no attribution) holds. Its **assumption was wrong**: I wrote that detections there "may be
   real unlabelled beats". In the five recordings checked they are residue after the electrodes were removed. Quoting
   5.4 alone would be misleading. Both numbers are reported, and 65.6 is the one a user with a removed sensor would
   experience.
3. **"Noise strata cannot be trusted."** Partly right. `noise_index` is relative to the QRS size of the whole
   recording, so a disconnected lead counts as clean. Development strata on NH use the dataset's own quality classes
   and are not affected; the L7 strata are, though only labelled time enters them.
4. **"AF false-S assumes every beat in AF is normal."** Yes. The 4.8 % V calls and true premature beats cannot be
   checked. The measure is an upper estimate of the error, the same one as in earlier rounds.
5. **"60 of 152 IRIDIA patients."** The subset was drawn at random by a fixed seed before any file was opened.
   Intervals reflect 50 patients with AF.

## 5. What survives
| Statement | Status |
|---|---|
| S2 calls 25–30 % of beats in AF supraventricular | **externally confirmed**, four independent populations |
| The rate is 1.8 to 2.5 times higher near an AF boundary | externally confirmed (IRIDIA-AF, Icentia, CPSC 2021) |
| Boundary errors are too rare to matter for the overall rate | externally confirmed (0.08 % of AF beats) |
| Noise raises false V strongly and does not lower V recall | externally confirmed (CPSC 2020), as in development |
| S2 calls V on a disconnected electrode | observed externally (nsrdb); cause checked post hoc in five recordings |
| An event validator lowers false V by 13–16 % at no recall cost | development only (NH) |
| A looser validator threshold reaches 20 % | hypothesis, read off the evaluation data |
| S2 finds at least 80 % of V beats in a new population | **not shown** |
| One-sided AF context helps near boundaries | not supported; training data cannot answer it |

## 6. Verdict
The round answered its question with **no**: RhythmCheck cannot yet separate real ventricular beats from noise and
changing rhythm reliably in unseen patients. Keeping S2 is the right decision. The most useful outcomes are negative: more
context features on the present training data are a dead end, and the easiest large gain is a lead-off check that needs
no learning at all.
