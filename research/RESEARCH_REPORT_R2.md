# Research Report — Round 2 (S-beat failure, AF false alarms, review target)

Round-1 report: `research/RESEARCH_REPORT.md` (still valid). This report covers only the round-2
questions. **[V]** = checked against the source in this or the previous session; **[R]** = recalled,
not re-verified — treat as a pointer, not a citation.

## 1. Research questions
- **Q-A (persistent S rhythm).** Why does a classifier that uses record-relative RR features fail when
  supraventricular beats are a large share of a patient's beats (DS2 record 232, svdb 865), and what
  label-free information fixes it?
- **Q-B (AF false alarms).** Why do atrial-fibrillation patients produce false S alarms, and how can
  this be reduced without suppressing real S beats?
- **Q-C (review target).** What exactly is the 72 % / 90 % "flagged for review" metric, and what
  limits it?

## 2. Supporting evidence (from this project)
| Evidence | Source |
|---|---|
| DS1 holds 944 S beats; no DS1 patient has > 13 % S beats. DS2 record 232 holds 75 % of DS2 S beats. | round-1 data audit |
| In svdb 865 (57 % S) the S beats come in a regular fast run: median RR 0.42 s vs 0.80 s for N beats. Inside the run, ratio-to-local-median ≈ 1.0 for S beats. | dev pool, this round |
| The round-1 model was trained on 22 patients, so S examples come from 18 patients. Adding the 78 svdb patients to training (1 seed) raised S recall on held-out DS1 patients from 0.47 to 0.71. | `results/cv_r2.json` smoke test |
| Only 16 of 944 DS1 S beats fall inside annotated AF/flutter. Under MIT-BIH conventions, irregular beats in AF are labelled N, not S. | `data/cache/pool_mitdb.npz` rhythm strings |
| AF model v1 (absolute RR allowed) gave p(AF) ≈ 1.0 inside a regular SVT run: it had learnt "fast = AF". | `scripts/train_af.py` v1 → v2 |
| Review metric (`scripts/evaluate.py`): share of S+V+F beats with pred ≠ N or confidence < τ. DS1-OOF capture was 0.946 at τ = 0.30, the lowest τ in the grid. On DS2 it was 0.72 (S 0.28, V 0.996). The gap comes from S detection, not from τ. | `models/predictor.json`, `results/ds2_eval.json` |

Note: `planning/SUCCESS_CRITERIA.md` S3 says "S+V". The code counts S+V+F (F is < 1 % of
abnormal beats). Round 2 keeps the code's definition and states it everywhere.

## 3. Relevant literature
| Topic | Finding | Ref |
|---|---|---|
| Inter-patient protocol | DS1/DS2 split; SVEB Se 75.9 %, VEB Se 77.7 % with LDA on RR and morphology features | de Chazal 2004 [V] |
| Inter-patient deep models | CNN/RNN models gain little over feature models on SVEB under the honest split | Guo et al., arXiv 1810.04121 [V] |
| Context features | A random forest with a segment-level context feature reports SVEB Se/PPV ≈ 0.78/0.76 on DS2 — i.e. rhythm context helps | PMC9455809 (abstract only; full text was behind a bot check) [V-abstract] |
| RR normalisation | Normalising RR by patient or local averages reduces inter-patient variation and is standard in SVEB detectors | Lin & Yang 2014 [R]; Mondéjar-Guerra 2019 [V] |
| Hierarchical rule | Commercial-style rules classify V first, then call S on RR prematurity relative to a recent-median reference. Default factor ≈ 0.875; the factor sets the FP/FN balance. | US patent text [V-snippet] |
| AF vs ectopy | RR-irregularity AF detectors lose accuracy in patients with ectopy/SVT; ectopic beats are a major AF false-positive source, and the reverse holds too | Kennedy et al. [V-abstract]; Frontiers Physiol 2021 PAC detector [V-abstract] |
| Database shift | Classifiers trained on MIT-BIH drop on other databases; cross-database testing (INCART, svdb) is recommended | Systematic review arXiv 2503.07276 [V-abstract] |
| Calibration | Temperature scaling (Guo 2017) | [V] |

## 4. Proposed methodology (mapped to hypotheses)
| ID | Hypothesis (falsifiable) | Method | Cost |
|---|---|---|---|
| H1 data coverage | S recall on held-out dev patients rises when training includes S-rich patients | train on DS1 ∪ svdb training folds vs DS1 only, same validation patients | none (data) |
| H2 rhythm context | Comparing a beat with upper RR quantiles (q75/q90 over ±32 beats), not the median, keeps premature beats "short" when they are the majority | 7 label-free RR features (`features.RHYTHM_NAMES`) | negligible |
| H3 AF context | An RR-only AF probability trained on an *independent* database (afdb) lets the beat model avoid S calls in AF | LightGBM on scale-free irregularity features, p_af as a beat-model input (soft, not a hard gate) | negligible |
| H4 absolute rate | Absolute RR (tachycardia) identifies SVT runs that ratios cannot | feature set with absolute RR | negligible |
| H5 waveform model | The CNN's advantage on S (round 1) holds with more training patients | hybrid CNN on the pool, N subsampled | ~1 h CPU |
| H6 τ | The review target fails because S detection fails, not because of τ | capture-vs-review curve on dev OOF | none |

Not pursued, and why:
- **Contrastive or domain-generalisation pre-training:** 100 dev patients is too few to make it reliable on CPU.
- **Sequence BiLSTM over beats:** the rhythm-context features (H2) test the same idea at 1 % of the cost. Revisit only if H2 helps but leaves a gap.
- **Focal loss:** class weights are already balanced, and round 1 found no gain from re-weighting (w0/w05).
- **Absolute P-wave features:** need a delineator that is reliable at 128 Hz (svdb). Deferred.

## 5. Expected benefits
- H1: large S gain on DS1-type patients.
- H2/H4: gain on high-S patients.
- H3: fewer AF false alarms.
- H6: if S improves, capture rises with no extra reviewer load.

## 6. Failure modes
- svdb is 128 Hz with an unspecified lead, so morphology learnt there may not transfer. Mitigation: report DS1 and svdb strata separately.
- AF context may suppress S beats during frequent ectopy. Mitigation: soft feature; check S beats with high p_af.
- The high-S stratum has only 6 patients, so any estimate is noisy. Report per patient.
- Record-relative "template" features break when abnormal beats are the majority. This is not addressed.

## 7. Computational requirements
CPU only: 12 threads, ~235 k dev beats. LightGBM ≈ 1 min per fold; CNN ≈ 5–8 min per fold with 30 % of N beats.

## 8. Experimental design
Patient-grouped 5-fold CV over the 100 dev patients × 3 seeds, pooled OOF per stratum. The selection
rule was frozen in `planning/DECISION_LOG.md` before any round-2 result. The final model is
evaluated once on INCART (reserved, never inspected) and once more on DS2 (historical holdout, 3rd look).

Sources: [de Chazal 2004](https://edepositireland.ie/handle/2262/17623) ·
[Guo et al.](https://arxiv.org/pdf/1810.04121) ·
[Segment-label context RF](https://pmc.ncbi.nlm.nih.gov/articles/PMC9455809/) ·
[Systematic review 2503.07276](https://arxiv.org/pdf/2503.07276) ·
[Hierarchical RR method (Huang 2014)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4085082/) ·
[Kennedy et al., AF RR algorithms](https://vufind.katalog.k.utb.cz/SummonRecord/FETCH-LOGICAL-i208t-76942960e8d0ac7f369fb602b00cf16d38fc0c7c1a1a395d2ce4f538cc5c53123) ·
[Frontiers 2021 PAC detection](https://www.frontiersin.org/journals/physiology/articles/10.3389/fphys.2021.678558/pdf) ·
[Mondéjar-Guerra 2019](https://ruc.udc.es/dspace/handle/2183/34480)
