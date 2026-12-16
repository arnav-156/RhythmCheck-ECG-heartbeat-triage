# Round-3 Research Report

Markers: **[V]** checked against a source in this round; **[R]** recalled from the literature, not
re-checked.

## 1. Questions
| ID | Question |
|---|---|
| Q-A | Why does the model miss S beats that are not premature (sustained SVT runs, ectopic atrial rhythm, S-dominant patients), and can atrial (P-wave) evidence or rhythm-state context fix this without losing premature S? |
| Q-B | Do atrial-activity statistics separate AF from frequent ectopy better than RR alone, i.e. cut false S calls in AF? |
| Q-C | Are aberrant S beats (wide QRS) better separated from V by a hierarchical model or by atrial evidence? |
| Q-D | Why did calibration regress in round 2, and how can it be fixed with development data only? Why did F recall regress? |

## 2. Mechanisms (from round-2 evidence on development patients)
**Non-premature S.** The model's S evidence is almost entirely RR-based (prematurity against the
record's own rhythm).
- svdb 865: SVT runs of up to 665 beats at a constant short RR. Inside a run every beat is "on
  time", so it is called N.
- svdb 822: S beats are only 6 % premature.
- In both, the only beat-level difference from sinus beats is the **P wave**: ectopic focus (shape,
  polarity) and PR interval. The **run onset** is a change of rhythm state.

**AF false S.** AF beats are irregular, so some are "premature" by RR. In AF there is no organised P
wave. P-wave absence is the defining atrial sign, and it is rate-independent [V: Ladavich & Ghoraani
2015, Biomed Signal Process Control 18:274–281, P-wave-absence GMM on the 9 features of the pre-QRS
segment].

**Aberrant S vs V.** A wide QRS makes an aberrant S look ventricular. The discriminating evidence is a
preceding premature P wave and fixed coupling to it.

**Calibration (dev finding, this round).**
- The round-2 ensemble averages a sharp LightGBM (cross-fitted ECE 0.004 alone) with a CNN that is
  mis-calibrated in a class-dependent way (0.044). One temperature cannot fix class-dependent error;
  the ensemble stays at 0.034.
- Class-balanced training also makes the probabilities reflect balanced priors. Any calibrator that
  restores true priors (vector scaling) moves the argmax towards N and destroys minority recall.
- So **decision and displayed probability must be decoupled.**
- Temperature scaling is known to degrade under dataset shift [V: Ovadia et al. 2019, NeurIPS], hence
  the leave-source-out check.

**F regression.** 373 of 438 development F beats are in one patient (record 208). Patient-grouped CV
therefore cannot estimate F generalisation (dev F recall ≈ 0.01–0.02 for every pooled model), and F
recall on any benchmark is a property of a few subjects.

## 3. Literature
| Work | Relevance | Status |
|---|---|---|
| de Chazal et al. 2004, IEEE TBME | Inter-patient DS1/DS2 split; RR + morphology LDA | [R] |
| Huang et al. 2014, BioMed Eng OnLine 13:90 | Hierarchical inter-patient classifier from RR intervals and random projections; SVEB Se 91.1 %, +P 42.2 % on DS2, showing that high S recall comes with low precision | [V] |
| Ladavich & Ghoraani 2015 | P-wave absence statistics (higher-order moments + downsampled pre-QRS segment) for rate-independent AF detection | [V] |
| Guo et al. 2017, ICML | Temperature, vector and matrix scaling | [R] |
| Ovadia et al. 2019, NeurIPS | Post-hoc calibration does not survive dataset shift; ensembles are more robust | [V] |
| Llamedo & Martínez 2011, IEEE TBME | Feature selection for inter-patient heartbeat classification; P-wave features help S only modestly in the inter-patient setting | [R] |
| Mondéjar-Guerra et al. 2019, BSPC | SVM ensembles on RR + wavelet/HOS morphology; inter-patient S remains the weak class | [R] |
| Kachuee et al. 2018; Mousavi & Afghah 2019 | Deep beat classifiers. High numbers often come from intra-patient splits or segment-level leakage, so they are not comparable | [R] |
| MIT-BIH annotation caveat | MIT-BIH P-wave-level annotations contain errors noted by experts, so P-wave-based labelling is noisy | [V] (search summary) |

No inter-patient study verified in this round reports a DS2 S recall gain from P-wave features
specifically [V: search found none].

## 4. Design consequences
- P-region features are cheap, label-free and per-record: correlation, distance, polarity and
  latency vs the record's dominant P, plus higher-order statistics. They are computed from the
  existing −250…−60 ms part of each beat window, so serving needs no new signal pass.
- Rhythm-state context: neighbour RR/P values, before-vs-after medians, run lengths of short-RR and
  odd-P beats.
- Calibration: vector scaling as a display layer on top of the balanced decision. Selection judges
  decision-ECE: the shown probability of the decided class.
- F: an explicit constraint, with a within-208 temporal check as the only available signal of F
  learnability. Patient-level F generalisation cannot be measured on the development data.

## 5. Results
See `experiments/EXPERIMENT_REPORT_R3.md` (development) and section 6 (locked benchmarks).

## 6. Locked-benchmark results
Filled in after the single final run.
