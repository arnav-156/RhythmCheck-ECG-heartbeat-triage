"""Model selection on DS1 only: GroupKFold by record (5 folds) x seeds, pooled out-of-fold metrics.

DS2 is never loaded here. Usage: python scripts/experiments.py CONFIG [CONFIG ...] [--seeds 3]
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

from rhythmcheck import data, metrics, model as M

CONFIGS = {
    "B0_majority": ("majority", None, 1.0),
    "B1_lr_rr": ("lr", "rr", 1.0),
    "B2_lr_rr_morph": ("lr", "rr_morph", 1.0),
    "A_lr_all": ("lr", "all", 1.0),
    "B_lgbm_rr_morph": ("lgbm", "rr_morph", 1.0),
    "B_lgbm_all": ("lgbm", "all", 1.0),
    "B_lgbm_all_w0": ("lgbm", "all", 0.0),
    "B_lgbm_all_w05": ("lgbm", "all", 0.5),
    "C_cnn": ("cnn", "rec", 1.0),
    "C_cnn_norec": ("cnn", "rr", 1.0),
    "C_cnn_w05": ("cnn", "rec", 0.5),
    "A_lr_invariant": ("lr", "invariant", 1.0),
    "B_lgbm_invariant": ("lgbm", "invariant", 1.0),
    "B_lgbm_ratios_rec": ("lgbm", "ratios_rec", 1.0),
    "B_lgbm_all_reg": ("lgbm_reg", "all", 1.0),
    "B_lgbm_invariant_reg": ("lgbm_reg", "invariant", 1.0),
    "B_lgbm_all_irreg_reg": ("lgbm_reg", "all_irreg", 1.0),
    "B_lgbm_invariant_irreg_reg": ("lgbm_reg", "invariant_irreg", 1.0),
    "A_lr_all_irreg": ("lr", "all_irreg", 1.0),
}


def load_ds1():
    d = np.load("data/cache/beats.npz")
    m = np.isin(d["rec"], data.DS1)
    return d["wave"][m], d["feat"][m], d["y"][m], d["rec"][m]


def fit_predict(kind, fs, power, seed, wave, feat, y, tr, te):
    if kind == "majority":
        p = np.zeros((len(te), M.K)); p[:, 0] = 1.0
        return p
    if kind == "lr":
        return M.proba(M.fit_lr(feat[tr][:, M.FEATURE_SETS[fs]], y[tr], power), feat[te][:, M.FEATURE_SETS[fs]])
    if kind in ("lgbm", "lgbm_reg"):
        cols = M.FEATURE_SETS[fs]
        m = M.fit_lgbm(feat[tr][:, cols], y[tr], power, seed, strong_reg=kind == "lgbm_reg")
        return M.proba(m, feat[te][:, cols])
    if kind == "cnn":
        cols = M.CNN_SIDE if fs == "rec" else M.FEATURE_SETS["rr"]
        m = M.fit_cnn(wave[tr], feat[tr][:, cols], y[tr], power, seed)
        return m.predict_proba(wave[te], feat[te][:, cols])
    raise ValueError(kind)


def summarize(y, p, folds):
    r = metrics.per_class(y, p.argmax(1))
    # cross-fitted temperature: T for fold k is fit on the other folds' OOF predictions
    pc = np.empty_like(p)
    for k in np.unique(folds):
        T = M.fit_temperature(p[folds != k], y[folds != k])
        pc[folds == k] = M.apply_temperature(p[folds == k], T)
    return {"S_se": r["S"]["se"], "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"],
            "V_ppv": r["V"]["ppv"], "F_se": r["F"]["se"], "macro_f1_NSV": r["macro_f1_NSV"],
            "accuracy": r["accuracy"], "ece_raw": metrics.ece(p, y), "ece_temp": metrics.ece(pc, y)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--seeds", type=int, default=3)
    args = ap.parse_args()
    wave, feat, y, rec = load_ds1()
    Path("results/oof").mkdir(parents=True, exist_ok=True)
    res_path = Path("results/cv_results.json")
    allres = json.loads(res_path.read_text()) if res_path.exists() else {}
    for name in args.configs:
        kind, fs, power = CONFIGS[name]
        t0, per_seed, probs = time.time(), [], []
        for seed in range(args.seeds):
            gkf = GroupKFold(n_splits=5, shuffle=True, random_state=seed)
            p, folds = np.zeros((len(y), M.K)), np.zeros(len(y), int)
            for k, (tr, te) in enumerate(gkf.split(feat, y, rec)):
                p[te] = fit_predict(kind, fs, power, seed, wave, feat, y, tr, te)
                folds[te] = k
            per_seed.append(summarize(y, p, folds))
            probs.append(p)
        agg = {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))]
               for k in per_seed[0]}
        agg["seconds"] = round(time.time() - t0, 1)
        # re-read before writing so concurrent runs of this script do not drop each other's rows
        allres = json.loads(res_path.read_text()) if res_path.exists() else {}
        allres[name] = agg
        np.save(f"results/oof/{name}.npy", np.stack(probs))
        res_path.write_text(json.dumps(allres, indent=1))
        print(name, {k: (round(v[0], 3), round(v[1], 3)) if isinstance(v, list) else v
                     for k, v in agg.items()}, flush=True)


if __name__ == "__main__":
    main()
