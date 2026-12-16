# Research Report — RhythmCheck (ECG heartbeat triage)

Date: 2026-12-16. Evidence labels: **[E]** established/verified from a primary or secondary source,
**[R]** recalled from literature but not re-verified this session (numbers "as reported"),
**[H]** hypothesis, **[S]** speculation.

## 1. Problem definition
Given a single-lead ECG segment (CSV or WFDB), detect every heartbeat, assign one of the five AAMI
EC57 classes (N normal, S supraventricular ectopic, V ventricular ectopic, F fusion, Q unknown/other),
show per-beat confidence, and raise a "needs human review" flag. It is a triage aid for a research
demo, not a diagnostic device. Data: MIT-BIH Arrhythmia Database (48 half-hour two-lead records,
360 Hz, ~110k annotated beats, 47 subjects) [E].

**The trap:** beats of one patient are highly self-similar. Random beat-level splits put the same
patient in train and test, and models score 98-99 % "accuracy" that collapses on new patients.
The 2026 preprint arXiv 2605.16441 reports SVEB recall moving from 9.7 % (subject-disjoint) to
90.0 % (random split) for the same model [E]. The required fix is the inter-patient DS1/DS2 split
of de Chazal et al. (2004) [E].

## 2. Methodology
Web search of primary sources (IEEE TBME, PMC, arXiv), recollection of the standard inter-patient
literature, and inspection of the dataset itself (beat counts per record computed locally once
downloaded, see `project_memory/RESEARCH_KNOWLEDGE.md`).

## 3. State of the art (inter-patient, MLII, AAMI classes)
| Work | Method | SVEB Se / +P | VEB Se / +P | Label |
|---|---|---|---|---|
| de Chazal, O'Dwyer, Reilly 2004, IEEE TBME 51(7) | weighted LDA on RR + morphology | 75.9 / 38.5 | 77.7 / 81.9 | VEB [E], SVEB [R] |
| Llamedo & Martinez 2011, IEEE TBME | LDA, RR + wavelet features, feature selection | ~77 / ~39 | ~82 / ~87 | [R] |
| Zhang et al. 2014, Comput Biol Med | feature selection + one-vs-one SVMs | 79.1 / 36.0 | 85.5 / 92.8 | [R] |
| Mondéjar-Guerra et al. 2019, BSPC 47:41-48 | ensemble of SVMs, one per feature family | ~78 / ~50 | ~95 / ~96 | method [E], numbers [R] |
| Sellami & Hwang 2019, ESWA | CNN + batch-weighted loss | ~82 / ~38 | ~97 / ~?? | [R] |
| Guo et al. 2018, arXiv 1810.04121 | DenseNet + GRU | reports SOTA | | [E] existence |
| Wang et al. 2021, PMC8181174 | adversarial CNN for subject invariance | reports gains | | [E] existence |

Takeaways [E/R]: (a) under the honest protocol, SVEB sensitivity tops out around 75-85 % with
**low precision (35-50 %)** — S beats look morphologically normal and are recognised mostly by
prematurity; (b) VEB is far easier (85-97 % Se); (c) F and Q are almost unlearnable (F: ~400 test
beats, mostly one record; Q: a handful of beats in DS2); (d) many deep-learning papers report
>99 % accuracy only because of intra-patient splits (Cao et al., arXiv 2206.14200 [E]).

## 4. Relevant findings that shape the design
1. **RR-interval features normalised to the patient's own rhythm** (RR_pre / local mean RR) are the
   main SVEB signal [E — de Chazal, Llamedo, Mondéjar all use them].
2. **DS2 S-beats are concentrated in record 232** (~1,380 of ~1,840 S beats) [R, to verify locally].
   A single record therefore dominates SVEB metrics → report per-record breakdown and a
   record-bootstrap confidence interval, not just a point estimate.
3. **Model selection on DS2 is a second, quieter leak** used by many papers [S/H about prevalence;
   the mechanism is certain]. We tune only with patient-grouped CV inside DS1.
4. **Class imbalance**: N ≈ 90 % of beats. Options: class-weighted loss, balanced sampling,
   threshold / prior adjustment. Weighting improves minority recall but destroys calibration of raw
   probabilities → must recalibrate after.
5. **Calibration under patient shift**: temperature scaling fit on held-out DS1 patients is the
   standard cheap method (Guo et al. 2017, ICML [E]); it fixes global over-confidence but cannot
   fix shift-induced errors [H — measured in experiments].
6. **Beat detection**: published classification numbers usually use the reference R-peak
   annotations. A real app must detect beats itself, so we also report end-to-end numbers with our
   own detector (matched to reference within 150 ms, the EC57 window [E]).
7. **Noise**: the MIT-BIH Noise Stress Test Database (nstdb) provides real baseline-wander (`bw`)
   and muscle-artefact (`ma`) recordings for controlled SNR injection [E].

## 5. Existing implementations
- `wfdb` (PhysioNet, MIT licence): record I/O, `processing.XQRS` QRS detector,
  `processing.compare_annotations` [E].
- Mondéjar-Guerra's code (released alongside the paper, GPL-style academic code) [R] — feature
  families (RR, wavelets, HOS, LBP, morphological) informed our feature set; not copied.
- Kaggle "Heartbeat" (Kachuee 2018) pre-segmented MIT-BIH CSV: **not usable** — beats are not
  tied to patients, so it cannot support an inter-patient split [E: dataset has no record IDs].

## 6. Competing approaches (detail in ARCHITECTURE_CANDIDATES.md)
A. Hand-crafted RR + morphology features → linear model (de Chazal-style).
B. Same features → gradient-boosted trees.
C. 1-D CNN on raw beat window + RR features (hybrid).
D. Record-normalised variants: features expressed relative to the record's own dominant beat (an
   unsupervised, label-free patient adaptation available at inference time) [H].

## 7. Known limitations of the field
Only 44 usable patients (training on 22) → high variance; results hinge on few records; labels
from 1970s-80s Holter tapes; single dataset → no external test set in this project (INCART or
SVDB would be the next step).

## 8. Research gaps / opportunities
- Honest end-to-end (detector + classifier) numbers are rarely reported.
- Uncertainty-aware triage ("how many abnormal beats are caught if a human reviews X % of beats")
  is rarely evaluated; it is exactly the product question here.
- Record-level self-normalisation is cheap and under-explored in deep models [H].

## 9. Evidence-backed conclusions
- Use DS1 (train, 22 records) / DS2 (test, 22 records), exclude paced 102/104/107/217.
- Headline metrics: S and V sensitivity and +P, macro-F1 over N/S/V, confusion matrix, ECE.
- Expect SVEB Se in 60-85 % with poor precision; anything >95 % would indicate a bug or leak.

## 10. Sources
- de Chazal P, O'Dwyer M, Reilly RB. IEEE TBME 51(7):1196-1206, 2004 — https://edepositireland.ie/handle/2262/17623
- DS1/DS2 beat counts table (Huang et al. 2014, BioMed Eng OnLine 13:90) — https://pmc.ncbi.nlm.nih.gov/articles/PMC4085082/
- Mondéjar-Guerra V et al. BSPC 47:41-48, 2019 — https://ruc.udc.es/dspace/handle/2183/34480
- Guo L et al. 2018 — https://arxiv.org/abs/1810.04121
- Mousavi S, Afghah F. 2018 (seq2seq inter/intra) — https://arxiv.org/abs/1812.07421
- Cao et al. 2022 (misleading intra-patient results) — https://arxiv.org/abs/2206.14200
- Subject-disjoint vs random split leakage, 2026 — https://arxiv.org/abs/2605.16441
- Wang et al. 2021 adversarial CNN — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8181174/
- Guo C et al. "On Calibration of Modern Neural Networks", ICML 2017.
- Moody GB, Mark RG. MIT-BIH Arrhythmia Database, PhysioNet. ANSI/AAMI EC57.

## 11. Unresolved research questions
1. Does a CNN beat engineered features under the inter-patient split on our budget (CPU only)?
2. How much does record-level normalisation help S/V recall?
3. How much do metrics drop end-to-end with detected (not annotated) R-peaks?
4. Is temperature scaling enough for usable confidence on unseen patients?
5. How fast do detector and classifier degrade under bw/ma noise?
