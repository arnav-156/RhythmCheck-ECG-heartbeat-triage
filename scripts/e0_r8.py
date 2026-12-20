"""Round-8 order test E0 (ROUND8_PROTOCOL.md section 3). 70 % of each DS1 recording is dead; the truth mask is used, so only
the order is tested. Recall of reference beats in the readable part. Usage: python -m scripts.e0_r8"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, evalr7 as E, metrics, validity as Q
from rhythmcheck.pipeline import Predictor, analyze
from scripts.corrupt_r8 import corrupt


class Truth:
    def __init__(self, a, b):
        self.a, self.b = a, b

    def states(self, sig, r):
        t = (np.arange(int(np.ceil(len(sig) / data.FS / Q.HOP_S))) + 0.5) * Q.HOP_S
        return ((t > self.a) & (t < self.b)).astype(np.int8)


def one(rec):
    sig, fs, smp, y = data.load_record(rec)
    n, pred, out = len(sig), Predictor.load("models"), {}
    a = int(0.3 * n)
    a -= a % int(Q.HOP_S * fs)
    for kind in ("off_white50", "off_residue", "off_drift"):
        x = corrupt(sig, fs, kind, a, n, np.random.default_rng(rec))
        g = Truth(a / fs, 1e9)
        for nm, kw in (("S2", {}), ("mask", {"gate": g, "remove": False}), ("remove", {"gate": g, "remove": True})):
            B = analyze(x, fs, pred, **kw).beats
            keep = smp < a - fs
            ref = np.round(smp[keep] * data.FS / fs).astype(int)
            ri, di = metrics.match_peaks(ref, B["sample"].to_numpy(), int(0.15 * data.FS))
            c = B["class"].to_numpy()[di]; yy = y[keep]
            out[f"{kind}|{nm}"] = {**{k: [int(((yy[ri] == i) & (c == k)).sum()), int((yy == i).sum())] for i, k in enumerate("NSV")},
                                   "falseV": int(((yy[ri] != 2) & (c == "V")).sum()), "falseS": int(((yy[ri] != 1) & (c == "S")).sum())}
    x = {}
    B = analyze(sig, fs, pred).beats  # intact recording, same readable part
    ri, di = metrics.match_peaks(ref, B["sample"].to_numpy(), int(0.15 * data.FS)); c = B["class"].to_numpy()[di]
    out["intact|S2"] = {**{k: [int(((yy[ri] == i) & (c == k)).sum()), int((yy == i).sum())] for i, k in enumerate("NSV")},
                        "falseV": int(((yy[ri] != 2) & (c == "V")).sum()), "falseS": int(((yy[ri] != 1) & (c == "S")).sum())}
    return rec, out


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as ex:
        R = dict(ex.map(one, data.DS1))
    P = {k: {**{c: sum(r[k][c][0] for r in R.values()) / sum(r[k][c][1] for r in R.values()) for c in "NSV"},
             **{c: sum(r[k][c] for r in R.values()) for c in ("falseV", "falseS")}} for k in R[101]}
    f = lambda m, c, i: [sum(r[f"{k}|{m}"][c][i] for k in ("off_white50", "off_residue", "off_drift")) for r in R.values()]
    d = {c: E.cluster_bootstrap(f("remove", c, 0), f("remove", c, 1), (f("mask", c, 0), f("mask", c, 1))) for c in "NSV"}
    Path("results/r8/e0_order.json").write_text(json.dumps({"pooled": P, "remove_minus_mask": d, "records": R}, indent=1))
    for k, v in P.items():
        print(k, {a: round(b, 3) for a, b in v.items()})
    print(d)
