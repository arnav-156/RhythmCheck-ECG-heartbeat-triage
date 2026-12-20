"""Round-8 gate fitting on development cells (ROUND8_PROTOCOL.md sections 3 and 10).
G1/G2 limits from CORE only; G3: five patient-grouped folds, three seeds, threshold of a fold from the other folds.
Writes results/r8/fit.json and data/cache/r8/g3_<seed>_<fold|full>.txt. Usage: python -m scripts.fit_r8"""
import json
from pathlib import Path

import numpy as np

from rhythmcheck import validity as Q
from scripts.corrupt_r8 import LOW, NO_ECG

C8, CAP = Path("data/cache/r8"), {"core": 0.0025, "clean": 0.005, "n1": 0.015, "low": 0.01}


def load():
    """Relative measurements, group, genuine beats and patient for every usable CORE and NH cell."""
    c = np.load(C8 / "cells_core.npz"); rec, kind, F, n = (c[k] for k in ("rec", "kind", "F", "n"))
    b = np.flatnonzero(np.concatenate([[True], (rec[1:] != rec[:-1]) | (kind[1:] != kind[:-1])]))
    G, ref = np.zeros_like(F), np.zeros(len(F), bool)
    for i, j in zip(b, [*b[1:], len(F)]):
        G[i:j], a = Q.relative(F[i:j]); ref[i:j] = a is not None
    grp = np.full(len(F), "", "U8")
    grp[(kind == "clean") & (n.sum(1) > 0)] = "core"
    inj = n[:, 0] == -1
    grp[inj & np.isin(kind, (*NO_ECG, "whole_residue"))] = "dead"; grp[inj & np.isin(kind, LOW)] = "low"
    m = grp != ""
    h = np.load(C8 / "cells_nh.npz"); H, st = h["F"], h["strip"]
    b = np.flatnonzero(np.concatenate([[True], (st[1:] != st[:-1]) | (h["rec"][1:] != h["rec"][:-1])]))
    GH, rh = np.zeros_like(H), np.zeros(len(H), bool)
    for i, j in zip(b, [*b[1:], len(H)]):
        GH[i:j], a = Q.relative(H[i:j]); rh[i:j] = a is not None
    gh = np.array(["clean", "n1", "n2"])[h["q"]]
    beats = np.concatenate([np.where(grp[m] == "core", n[m].sum(1), 1), h["n"][:, [0, 2]].sum(1)])  # NH 'A' labels are not genuine beats
    return (np.concatenate([G[m], GH]), np.concatenate([ref[m], rh]), np.concatenate([grp[m], gh]).astype("U8"), beats,
            np.concatenate([rec[m].astype(int), h["rec"] + 10**6]))


def limits(G, grp, beats):
    core, low = grp == "core", grp == "low"
    q = lambda x, w, p: float(np.sort(x)[np.searchsorted(np.cumsum(w[np.argsort(x, kind="stable")]), p * w.sum())])
    c = {"amp": q(G[core, 0], beats[core], 0.001), "recur": float(np.quantile(G[low, 1], 0.005)), "contrast": float(np.quantile(G[low, 4], 0.005))}
    return c, {**c, "u_recur": q(G[core, 1], beats[core], 0.001), "u_agree": q(G[core, 3], beats[core], 0.001), "u_contrast": q(G[core, 4], beats[core], 0.001)}


def threshold(p, grp, beats):
    """Smallest threshold (most sensitive) that respects every cap."""
    t = 0.0
    for g, cap in CAP.items():
        m = grp == g; o = np.argsort(-p[m]); w = np.cumsum(beats[m][o]) / beats[m].sum()
        k = np.searchsorted(w, cap, "right")
        t = max(t, float(np.nextafter(p[m][o][min(k, m.sum() - 1)], 1)))
    return t


def fit(G, grp, seed):
    import lightgbm as lgb
    y, w = np.isin(grp, ("dead", "n2")), np.zeros(len(grp))
    for gs in (("dead", "n2"), ("core", "low", "clean", "n1")):
        for g in gs:
            w[grp == g] = 1 / len(gs) / (grp == g).sum()
    return lgb.LGBMClassifier(n_estimators=150, num_leaves=8, learning_rate=0.05, min_child_samples=200, random_state=seed,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, n_jobs=4, verbose=-1).fit(G, y, sample_weight=w * len(y) / w.sum()).booster_


def table(st, grp, beats):
    r = {}
    for g in ("core", "low", "clean", "n1", "n2", "dead"):
        m = grp == g
        r[g] = {"cells_invalid": float((st[m] > 0).mean()), "beats_lost": float(beats[m & (st > 0)].sum() / beats[m].sum()) if g not in ("dead", "low") else None}
    return r


def main():
    G, ref, grp, beats, pat = load()
    g1, g2 = limits(G, grp, beats)
    out = {"G1": {"cfg": g1}, "G2": {"cfg": g2}, "G3": {"seeds": {}}, "groups": {g: int((grp == g).sum()) for g in np.unique(grp)}}
    dec = lambda cfg, i, m=None: np.where(ref[i], Q.decide(G[i], True, cfg, m), Q.decide(G[i], False, cfg, m))
    al = np.ones(len(G), bool)
    for k in ("G1", "G2"):
        out[k]["cells"] = table(dec(out[k]["cfg"], al), grp, beats)
    up = np.unique(pat)
    for s in range(3):
        f = np.zeros(len(pat), int); pm = np.random.default_rng(s).permutation(len(up)); f = (pm % 5)[np.searchsorted(up, pat)]
        p = np.zeros(len(pat))
        for k in range(5):
            b = fit(G[f != k], grp[f != k], s); b.save_model(C8 / f"g3_{s}_{k}.txt"); p[f == k] = b.predict(G[f == k])
        th = [threshold(p[f != k], grp[f != k], beats[f != k]) for k in range(5)]
        st = np.zeros(len(pat), int)
        for k in range(5):
            import lightgbm as lgb
            st[f == k] = dec({**g1, "theta": th[k]}, f == k, lgb.Booster(model_file=str(C8 / f"g3_{s}_{k}.txt")))
        b = fit(G, grp, s); b.save_model(C8 / f"g3_{s}_full.txt")
        out["G3"]["seeds"][s] = {"theta_folds": th, "theta_full": threshold(p, grp, beats), "cells": table(st, grp, beats), "gain": dict(zip(Q.CELL_NAMES, b.feature_importance("gain").round().tolist())),
                                 "fold_of": {str(int(u)): int(v % 5) for u, v in zip(up, pm)}}
    Path("results/r8/fit.json").write_text(json.dumps(out, indent=1))
    for k in ("G1", "G2"):
        print(k, {a: round(b, 3) for a, b in out[k]["cfg"].items()}, {g: {a: None if b is None else round(b, 4) for a, b in v.items()} for g, v in out[k]["cells"].items()})
    for s, v in out["G3"]["seeds"].items():
        print("G3", s, np.round(v["theta_folds"], 3), round(v["theta_full"], 3), {g: {a: None if b is None else round(b, 4) for a, b in x.items()} for g, x in v["cells"].items()}, v["gain"])


if __name__ == "__main__":
    main()
