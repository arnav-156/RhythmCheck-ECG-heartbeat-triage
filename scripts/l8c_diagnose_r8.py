"""Post-run description of the V calls S2 makes in normal CinC 2017 recordings (no tuning; L8-C is consumed).
Every 10th normal recording. Usage: python -m scripts.l8c_diagnose_r8"""
import csv
import json
from itertools import islice
from pathlib import Path

import numpy as np

from rhythmcheck.data import FS
from rhythmcheck.pipeline import Predictor, analyze
from scripts.final_eval_r8 import CD, cinc

lab = dict(csv.reader(open(CD / "REFERENCE-v3.csv")))
P, rows, n, neg = Predictor.load("models"), [], 0, []
for rec, x in islice((r for r in cinc() if lab[r[0]] == "N"), 0, None, 10):
    a = analyze(x, 300.0, P); B = a.beats; n += 1
    t, s = B.time_s.to_numpy(), a.signal; d = len(s) / FS
    amp = np.array([np.ptp(s[max(0, i - 43):i + 43]) for i in B["sample"]]); pol = s[B["sample"].to_numpy()]
    rr = np.diff(t, prepend=t[0] - np.median(np.diff(t))); neg.append(float(np.median(pol) < 0))
    for i in range(len(B)):
        rows.append((B["class"][i] == "V", t[i] < 1.5 or t[i] > d - 1.5, amp[i] / np.median(amp), rr[i] / np.median(rr), neg[-1], B["confidence"][i]))
V, edge, amp, rr, ng, conf = np.array(rows, float).T
V = V > 0; q = lambda v: [float(z) for z in np.percentile(v, [10, 50, 90])]
out = {"recordings": n, "beats": len(V), "V_share": float(V.mean()), "V_share_first_last_1.5s": float(V[edge > 0].mean()), "V_share_elsewhere": float(V[edge == 0].mean()),
       "share_of_V_at_edges": float((edge[V] > 0).mean()), "amp_rel_V": q(amp[V]), "amp_rel_other": q(amp[~V]), "rr_rel_V": q(rr[V]), "recordings_with_negative_R": float(np.mean(neg)),
       "V_share_negative_R": float(V[ng > 0].mean()), "V_share_positive_R": float(V[ng == 0].mean()), "V_confidence": q(conf[V])}
Path("results/r8/l8_c_diagnosis.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
