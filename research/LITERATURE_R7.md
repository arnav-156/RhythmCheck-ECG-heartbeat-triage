# Round 7 literature notes

Scope: only work that changed a Round-7 design decision. Abstract-level reading unless stated. Earlier notes:
`AF_RESEARCH.md`, `NOISE_ANALYSIS.md`, `DATASET_RESEARCH_R6.md`.

| Source | What it says | Effect here |
|---|---|---|
| Butkuvienė 2021, according to PubMed ([DOI](https://doi.org/10.1109/TBME.2021.3067698)) | AF-detector performance differs considerably with beat-, segment- or episode-level comparison; atrial premature beats and noise level matter | AF metrics are defined per beat *and* reported per distance to the boundary and per patient; the definition is frozen first |
| Butkuvienė 2024, according to PubMed ([DOI](https://doi.org/10.1109/TBME.2023.3293252)) | AF episode patterns from detectors are sensitive to detection errors and to how poor-quality stretches are handled | poor-quality stretches are reported, never silently removed |
| Halvaei 2021, according to PubMed ([DOI](https://doi.org/10.3390/s21165548)) | Restricting analysis to high-quality segments risks excluding significant arrhythmia episodes | supports flagging uncertain events over discarding segments; segment-level exclusion is not a candidate |
| Di Marco 2012, according to PubMed ([DOI](https://doi.org/10.1088/0967-3334/33/9/1435)) | Simple contaminant rules matched a supervised classifier and can tell the user why a signal is poor | every rejected or uncertain event carries a readable reason |
| Sološenko 2019, according to PubMed ([DOI](https://doi.org/10.1088/1361-6579/ab029c)) | False AF alarms fell when signal quality was assessed and ectopic beats were suppressed before rhythm analysis, at a cost in analysable data | extra detections may also corrupt rhythm features: hypothesis B7 in the plan |
| Bachi 2023, according to PubMed ([DOI](https://doi.org/10.1109/TBME.2023.3288701)) | Simulated time-varying noise trained a quality-control network about as well as real ECGs | supports training the event validator on nstdb noise added to labelled ECG |
| Behar 2013 and Johnson 2015 (cited in round 6) | Agreement between two QRS detectors is a strong quality index | `agree` and `agree_frac` event features |
| Holter PVC practice, [PMC6932368](https://pmc.ncbi.nlm.nih.gov/articles/PMC6932368) and related patents found by web search (snippets only) | PVC morphology recurs within a patient; artefact is rejected by morphology and coupling checks | `repeat_top`, `repeat_med`, `rr_min`, `rr_sum` event features |

**Gap.** No source was found that measures false S calls by distance to an AF boundary. Two narrower PubMed queries
returned nothing, so this is "not found", not "does not exist".
