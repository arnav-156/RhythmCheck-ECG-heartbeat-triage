# Research Knowledge (confirmed facts, with source)

| Fact | Source |
|---|---|
| DS1 beats N/S/V/F/Q = 45866/944/3788/415/8 (total 51021); DS2 = 44259/1837/3221/388/7 (49712) | computed locally from `data/cache/beats.npz`; matches Huang 2014 table (±1 beat) |
| 75 % of DS2 S beats (1382/1837) come from record 232 | computed locally |
| DS1 S beats concentrated in 209 (383), 201 (128), 220 (94), 223 (73) | computed locally |
| Random beat split inflates S recall 0.11 → 0.95, accuracy 0.936 → 0.993 for the same LightGBM | `results/trap_demo.json` |
| de Chazal 2004 VEB Se 77.7 %, +P 81.9 % | abstract, edepositireland.ie/handle/2262/17623 |
| Squared-derivative QRS envelope misses normal beats next to large PVCs (228: Se 0.86) | `experiments/scratch/detector_sweep.py` |
| Record 207 contains an unannotated ventricular-flutter episode → apparent detector FPs | MIT-BIH docs + sweep (207 +P 0.81) |
| Under GroupKFold on DS1, temperature fitted on other patients can *worsen* ECE for class-weighted LR | `results/cv_results.json` (A_lr_all 0.077 → 0.120) |
| MIT-BIH licence: ODC Attribution v1.0 (redistributing short excerpts with attribution is allowed) | PhysioNet project page |
