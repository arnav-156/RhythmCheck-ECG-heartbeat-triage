# Round 6 literature and technical review (Phase 2)

**Method.** PubMed searches on 2026-12-19. Metadata and DOIs were taken from PubMed records, and only
papers whose abstracts were read are cited. Gaps that could not be checked are stated as such.

## Track A: AF-conducted beats vs supraventricular ectopy
- **de Chazal, O'Dwyer & Reilly 2004**, IEEE TBME 51:1196 ([DOI](https://doi.org/10.1109/TBME.2004.827359)).
  - The inter-patient DS1/DS2 protocol and the RR-interval + morphology LDA that set the project's targets:
    SVEB Se 75.9 % / +P 38.5 %, VEB Se 77.7 %.
  - Its SVEB evidence is mostly RR prematurity, the cue that fails in AF (round-5 F1).
- **Tateno & Glass 2001**, Med Biol Eng Comput 39:664 ([DOI](https://doi.org/10.1007/BF02345439)).
  - AF is characterised by the *distribution* of RR and ΔRR intervals (coefficient of variation, density
    histograms).
  - Implication: a beat's prematurity should be read relative to its neighbourhood's distribution, not to
    a global or upper-quantile RR.
- **Petrėnas, Marozas & Sörnmo 2015**, Comput Biol Med 65:184
  ([DOI](https://doi.org/10.1016/j.compbiomed.2015.01.019)).
  - A low-complexity AF detector on an 8-beat window with **ectopic-beat filtering and bigeminal
    suppression** before the RR-irregularity measure.
  - This is the direct basis for A6: after removing short-long couplets, irregularity stays in AF and
    vanishes around isolated PACs.
  - Limitation: it was designed for AF detection, not beat labelling, and tuned on afdb (our AF-model
    data).
- **Hickey, Heneghan & de Chazal 2004**, Ann Biomed Eng 32:677
  ([DOI](https://doi.org/10.1023/b:abme.0000030233.39769.a4)).
  - RR dynamics plus APC counts characterise paroxysmal-AF subjects.
  - It shows APCs and AF co-occur in the same patients, so an "AF ⇒ N" shortcut must hurt real S. This
    is consistent with AF2/AF3/AF3b losing svdb S recall.
- **Ladavich & Ghoraani 2014**, IEEE EMBC 2014:54 ([DOI](https://doi.org/10.1109/EMBC.2014.6943527)).
  - AF detection from **P-wave absence** with a Gaussian mixture over sinus-P features. It is
    rate-independent and decides within a few beats.
  - It supports atrial-activity evidence (the ATR block, already deployed) as complementary to RR. It needs
    reliable P waves, which wearable noise degrades.

**Expected effect of A6:**
- fewer S calls in AF;
- unchanged S on isolated PACs;
- a possible loss on frequent, irregular ectopy (multifocal), which behaves like AF locally.

**Failure mode to watch:** svdb records with frequent S (high-S subgroup).

## Track B: sustained / non-premature S
- **Bagliani, Leonelli & Padeletti 2017**, Card Electrophysiol Clin 9:365
  ([DOI](https://doi.org/10.1016/j.ccep.2017.05.001)).
  - P-wave morphology reflects the site of atrial activation.
  - Ectopic, retrograde and wandering-pacemaker activation produce distinct P morphologies.
  - This supports morphology-relative-to-sinus as the S cue when timing is regular.
- **Gap.** We found no PubMed-indexed method for picking an *uncontaminated* sinus reference in single-lead
  ambulatory ECG. B6's slow-quarter rule is our own heuristic.
  - It assumes ectopic atrial runs are faster than sinus. That is false for slow ectopic escape rhythms,
    a stated failure mode.
  - The D-B diagnostic shows it removes contamination on our development high-S records.

## Track C: noise
- **Behar, Oster, Li & Clifford 2013**, IEEE TBME 60:1660
  ([DOI](https://doi.org/10.1109/TBME.2013.2240452)).
  - ECG signal-quality indices for false-alarm reduction. Bad-quality segments were generated with the
    **Noise Stress Test Database**.
  - SQI performance **depends on the rhythm**; the authors conclude SQIs should be rhythm specific.
  - This is consistent with our P1/N3 failures: a generic quality gate hides real V.
- **Johnson, Behar, Andreotti, Clifford & Oster 2015**, Physiol Meas 36:1665
  ([DOI](https://doi.org/10.1088/0967-3334/36/8/1665)).
  - The ECG SQI there is the **agreement between two distinct peak detectors**.
  - This is a candidate detection-confidence signal for future work. It is not tested this round: it would
    add a second detector to serving (latency) and needs its own pre-registration.
- **Jang et al. 2023**, IEEE EMBC 2023:1 ([DOI](https://doi.org/10.1109/EMBC40787.2023.10339980)).
  - Deep models remain fragile to electrode-motion, muscle and baseline noise **even with
    data-augmentation training**.
  - So C6 (augmentation) is expected to help only partly. The study is a deep-model result; our classifier
    is a LightGBM on engineered features.

## Track D: fiducials and inter-patient shift
- **Chen et al. 2020**, IEEE EMBC 2020:304 ([DOI](https://doi.org/10.1109/EMBC44109.2020.9175928)).
  - Unsupervised domain adaptation for inter-patient beat classification, using unlabelled data from the
    new record.
  - Not adopted: it needs per-record adaptation at serving time (cost, and determinism) and a deep model.
  - Our record-normalised features are a lightweight form of the same idea.
- **No PubMed-indexed study** was found on training with *both* annotation and detector fiducials. D6 is a
  standard augmentation argument (invariance to a nuisance shift), tested empirically.

## Calibration and selective prediction
- **Calibration.** No new method this round. Vector scaling (D5) stays; the label-shift EM failure (CAL2)
  is already documented.
- **Selective prediction** (the review flag) is evaluated at a fixed capture. Abstention may not hide
  errors: the review fraction is constrained by C9.

## What is not adopted and why
| Option | Why not |
|---|---|
| Large deep models (transformers, GRU sequence) | A3 (GRU) failed in round 3; RAM budget; no evidence that capacity is the bottleneck |
| Per-record domain adaptation at serving | Determinism, latency, and complexity versus the evidence available |
| Rhythm-specific SQI / second detector | Needs new labelled quality data and a new serving component; future work |
