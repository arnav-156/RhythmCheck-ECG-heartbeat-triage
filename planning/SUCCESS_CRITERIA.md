# Success Criteria

All DS2 numbers are computed once per finalist model; no hyper-parameter is chosen using DS2.

## Primary (derived from the honest-protocol literature, RESEARCH_REPORT §3)
| ID | Criterion | Target | Source of target |
|---|---|---|---|
| P1 | VEB sensitivity on DS2 (reference R-peaks) | ≥ 77.7 % | de Chazal 2004 VEB Se (verified) |
| P2 | SVEB sensitivity on DS2 | ≥ 75.9 % | de Chazal 2004 SVEB Se (recalled) |
| P3 | Selected model beats both baselines B1, B2 on macro-F1 over N/S/V on DS2 | strictly higher | brief: "beats baselines" |
| P4 | Per-class P/R + confusion matrix + ECE + reliability diagram produced | present | brief |

## Secondary
| ID | Criterion | Target | Source |
|---|---|---|---|
| S1 | ECE (top-label, 15 bins) after temperature scaling on DS1 held-out patients | < uncalibrated ECE | Guo 2017 method |
| S2 | QRS detector on DS2 (150 ms window) | Se ≥ 99 %, +P ≥ 99 % | typical published detector performance on MIT-BIH [R] |
| S3 | Triage flag: share of S+V beats on DS2 that are flagged | ≥ 90 % at the τ chosen on DS1 CV | product requirement (triage favours sensitivity); not from literature |
| S4 | Noise robustness: curve of S/V Se vs SNR for bw and ma noise | reported | brief stretch |

## Functional acceptance
F1 CSV upload (1 or 2 columns, header optional, fs input) works. F2 WFDB upload (.hea+.dat [+.atr])
works. F3 demo records load. F4 invalid input → readable error, no stack trace. F5 disclaimer
visible on every page. F6 model card page. F7 usable at 375 px width. F8 cold start < 60 s.

## Failure conditions
Any DS2-based tuning; SVEB Se < 60 % (well below every published honest result → signals a bug);
any reported overall accuracy without minority recall next to it; app crash on malformed input.
