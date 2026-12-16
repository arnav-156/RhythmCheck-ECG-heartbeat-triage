"""Round-2 model selection on the development pool (DS1 + svdb, 100 patients).

GroupKFold by patient over the whole pool; a config's `train` decides which training-fold patients
it may learn from ("ds1" = round-1 setting, "pool" = DS1 + svdb). Validation always covers all
100 patients, reported per stratum. DS2 and INCART are never loaded here.

Usage: python -m scripts.experiments_r2 CONFIG [CONFIG ...] [--seeds 3]
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

from rhythmcheck import data, features as F, metrics, model as M
from rhythmcheck.pipeline import load_booster

CONFIGS = {  # name: (kind, feature set, training patients)
    "R0_lgbmreg_invirreg_ds1": ("lgbm_reg", "invariant_irreg", "ds1"),
    "R1_lgbmreg_invirreg_pool": ("lgbm_reg", "invariant_irreg", "pool"),
    "R2_lgbmreg_invrhythm_pool": ("lgbm_reg", "inv_rhythm", "pool"),
    "R3_lgbmreg_invaf_pool": ("lgbm_reg", "inv_af", "pool"),
    "R4_lgbmreg_invrhythmaf_pool": ("lgbm_reg", "inv_rhythm_af", "pool"),
    "R5_lgbm_invrhythmaf_pool": ("lgbm", "inv_rhythm_af", "pool"),
    "R6_lgbm_allrhythmaf_pool": ("lgbm", "all_rhythm_af", "pool"),
    "R7_lgbmreg_allrhythmaf_pool": ("lgbm_reg", "all_rhythm_af", "pool"),
    "R8_lr_invrhythmaf_pool": ("lr", "inv_rhythm_af", "pool"),
    "R9_lgbmreg_invrhythmaf_ds1": ("lgbm_reg", "inv_rhythm_af", "ds1"),
    "B1r_lr_rr_pool": ("lr", "rr", "pool"),
    "B2r_lr_rrmorph_pool": ("lr", "rr_morph", "pool"),
    "C0_cnn_ds1": ("cnn", "cnn_side", "ds1"),
    "C1_cnn_pool": ("cnn", "cnn_side", "pool"),
    "C2_cnn_rhythmaf_pool": ("cnn", "rr_rhythm_af", "pool"),
}
AF = ("AFIB", "AFL")


def load_pool():
    """X = beat features + rhythm features + p_af, for DS1 and svdb, in record order."""
    b, rh = np.load("data/cache/beats.npz"), np.load("data/cache/pool_mitdb.npz")["rhythm"]
    s = np.load("data/cache/pool_svdb.npz")
    m = np.isin(b["rec"], data.DS1)
    af = load_booster("models/af_lgbm.txt")
    parts = [(b["wave"][m], b["feat"][m], b["y"][m], b["rec"][m], rh[m]), (s["wave"], s["feat"], s["y"], s["rec"], s["rhythm"])]
    W, X, Y, R, RH = [], [], [], [], []
    for w, f, y, rec, rhy in parts:
        for r in np.unique(rec):  # records are contiguous in the caches
            i = rec == r
            fr = f[i][:, :65]  # round-1 columns; rhythm + p_af recomputed from rr_pre exactly as extract() does
            pre = fr[:, 0]
            X.append(np.column_stack([fr, F.rhythm_features(pre), af.predict(F.af_inputs(pre))]))
            W.append(w[i]); Y.append(y[i]); R.append(rec[i]); RH.append(rhy[i])
    return np.concatenate(W), np.concatenate(X).astype(np.float32), np.concatenate(Y), np.concatenate(R), np.concatenate(RH)


def strata(y, rec, rhythm):
    s_frac = {r: (y[rec == r] == 1).mean() for r in np.unique(rec)}
    hi = [r for r, f in s_frac.items() if f >= 0.2]
    return {"ds1": np.isin(rec, data.DS1), "svdb": rec >= 800, "highS": np.isin(rec, hi),
            "af": np.isin(rhythm, AF)}, hi


def fit_predict(kind, fs, seed, W, X, y, tr, te, n_sub=0.3):
    if kind == "lr":
        return M.proba(M.fit_lr(X[tr][:, M.FEATURE_SETS[fs]], y[tr]), X[te][:, M.FEATURE_SETS[fs]])
    if kind in ("lgbm", "lgbm_reg"):
        cols = M.FEATURE_SETS[fs]
        return M.proba(M.fit_lgbm(X[tr][:, cols], y[tr], 1.0, seed, strong_reg=kind == "lgbm_reg"), X[te][:, cols])
    if kind == "cnn":
        cols = M.CNN_SIDE if fs == "cnn_side" else M.FEATURE_SETS[fs]
        # ponytail: keep 30 % of N training beats (all others) to bound CPU time; class weights rebalance
        rng = np.random.default_rng(seed)
        tr = tr[(y[tr] != 0) | (rng.random(len(tr)) < n_sub)]
        m = M.fit_cnn(W[tr], X[tr][:, cols], y[tr], 1.0, seed)
        return m.predict_proba(W[te], X[te][:, cols])
    raise ValueError(kind)


def summarize(y, p, folds, rec, st):
    pc = np.empty_like(p)  # cross-fitted temperature
    for k in np.unique(folds):
        pc[folds == k] = M.apply_temperature(p[folds == k], M.fit_temperature(p[folds != k], y[folds != k]))
    out = {"ece_raw": metrics.ece(p, y), "ece_temp": metrics.ece(pc, y)}
    pred = p.argmax(1)
    for name, m in st.items():
        if name == "af":  # S false alarms among non-S beats inside AF/flutter (DS1 only has rhythm labels)
            nm = m & (y != 1)
            out["af_S_false_rate"] = float((pred[nm] == 1).mean()); out["af_beats"] = int(nm.sum())
            continue
        r = metrics.per_class(y[m], pred[m])
        out.update({f"{name}_{k}": v for k, v in {"S_se": r["S"]["se"], "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"],
                    "V_ppv": r["V"]["ppv"], "mF1": r["macro_f1_NSV"], "acc": r["accuracy"]}.items()})
    rs = [(pred[(rec == r) & (y == 1)] == 1).mean() for r in np.unique(rec) if ((rec == r) & (y == 1)).sum() >= 20]
    out["patient_S_recall_median"], out["patients_S20"] = float(np.median(rs)), len(rs)
    ab = np.isin(y, [1, 2, 3])
    for tau in (0.5, 0.7, 0.9):
        flag = (pred != 0) | (pc.max(1) < tau)
        out[f"capture@{tau}"], out[f"review@{tau}"] = float(flag[ab].mean()), float(flag.mean())
    out["score"] = (out["ds1_mF1"] + out["svdb_mF1"]) / 2
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="+")
    ap.add_argument("--seeds", type=int, default=3)
    args = ap.parse_args()
    W, X, y, rec, rhythm = load_pool()
    st, hi = strata(y, rec, rhythm)
    print(f"pool: {len(y)} beats, {len(np.unique(rec))} patients, counts {np.bincount(y).tolist()}, highS {hi}", flush=True)
    Path("results/oof_r2").mkdir(parents=True, exist_ok=True)
    res_path = Path("results/cv_r2.json")
    for name in args.configs:
        kind, fs, train = CONFIGS[name]
        t0, per_seed, probs = time.time(), [], []
        for seed in range(args.seeds):
            p, folds = np.zeros((len(y), M.K)), np.zeros(len(y), int)
            for k, (tr, te) in enumerate(GroupKFold(5, shuffle=True, random_state=seed).split(X, y, rec)):
                if train == "ds1":
                    tr = tr[rec[tr] < 800]
                p[te] = fit_predict(kind, fs, seed, W, X, y, tr, te)
                folds[te] = k
            per_seed.append(summarize(y, p, folds, rec, st)); probs.append(p)
        agg = {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))] for k in per_seed[0]}
        agg["seconds"] = round(time.time() - t0, 1)
        agg["config"] = [kind, fs, train]
        allres = json.loads(res_path.read_text()) if res_path.exists() else {}
        allres[name] = agg
        res_path.write_text(json.dumps(allres, indent=1))
        np.save(f"results/oof_r2/{name}.npy", np.stack(probs).astype(np.float32))
        keys = ["score", "ds1_S_se", "ds1_S_ppv", "svdb_S_se", "svdb_S_ppv", "highS_S_se", "ds1_V_se", "svdb_V_se",
                "af_S_false_rate", "patient_S_recall_median", "ece_temp", "capture@0.5", "review@0.5"]
        print(name, {k: round(agg[k][0], 3) for k in keys}, agg["seconds"], "s", flush=True)


if __name__ == "__main__":
    main()
