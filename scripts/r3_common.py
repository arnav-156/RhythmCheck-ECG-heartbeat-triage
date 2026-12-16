"""Round-3 development helpers: identical folds to round 2, extended metrics, cross-fitted calibrators.

Development data only (DS1 + svdb). Locked benchmarks are never loaded here.
"""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from sklearn.model_selection import GroupKFold

from rhythmcheck import metrics, model as M
from scripts.experiments_r2 import summarize

RES = Path("results/cv_r3.json")
OOF = Path("results/oof_r3")


def folds_for(seed, X, y, rec):
    f = np.zeros(len(y), int)
    for k, (_, te) in enumerate(GroupKFold(5, shuffle=True, random_state=seed).split(X, y, rec)):
        f[te] = k
    return f


def classwise_ece(p, y, n_bins=15):
    out = []
    for c in range(p.shape[1]):
        pc, yc, e = p[:, c], (y == c), 0.0
        bins = np.linspace(0, 1, n_bins + 1)
        for lo, hi in zip(bins[:-1], bins[1:]):
            m = (pc > lo) & (pc <= hi) if lo > 0 else (pc >= lo) & (pc <= hi)
            if m.any():
                e += m.mean() * abs(yc[m].mean() - pc[m].mean())
        out.append(e)
    return float(np.mean(out)), [float(v) for v in out]


def calib_metrics(p, y):
    oh = np.eye(p.shape[1])[y]
    cw, per = classwise_ece(p, y)
    return {"ece": metrics.ece(p, y), "classwise_ece": cw, "brier": float(((p - oh) ** 2).sum(1).mean()),
            "logloss": float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean())}


# ---- calibrators (fit on (p, y); return a function p -> p') ----
def fit_temp(p, y):
    T = M.fit_temperature(p, y)
    return lambda q: M.apply_temperature(q, T)


def fit_vector(p, y):
    """Vector scaling on log-probabilities: z'_c = a_c z_c + b_c (Guo et al. 2017)."""
    z = np.log(np.clip(p, 1e-12, 1)).astype(np.float64)
    k = z.shape[1]

    def nll(t):
        a, b = t[:k], t[k:]
        s = z * a + b
        s -= s.max(1, keepdims=True)
        return -(s[np.arange(len(y)), y] - np.log(np.exp(s).sum(1))).mean()
    t = minimize(nll, np.r_[np.ones(k), np.zeros(k)], method="L-BFGS-B").x

    def apply(q):
        s = np.log(np.clip(q, 1e-12, 1)) * t[:k] + t[k:]
        s = np.exp(s - s.max(1, keepdims=True))
        return s / s.sum(1, keepdims=True)
    apply.ab = (t[:k].tolist(), t[k:].tolist())  # for Predictor.meta["vector"]
    return apply


def crossfit(p, y, folds, fitter):
    out = np.empty_like(p)
    for k in np.unique(folds):
        out[folds == k] = fitter(p[folds != k], y[folds != k])(p[folds == k])
    return out


def full_summary(y, p_cal, p_raw, folds, rec, st, within208=None):
    """Round-2 summary (computed on raw p, its own cross-fitted T for ECE/triage) plus round-3 extras on p_cal."""
    out = summarize(y, p_cal, folds, rec, st)  # p_cal is already calibrated; summarize's extra T is ~1
    pred = p_cal.argmax(1)
    r = metrics.per_class(y, pred)
    out.update({"F_se": r["F"]["se"], "F_ppv": r["F"]["ppv"], "S_to_V": int(((y == 1) & (pred == 2)).sum()),
                "V_to_S": int(((y == 2) & (pred == 1)).sum())})
    out.update({f"cal_{k}": v for k, v in calib_metrics(p_cal, y).items()})
    for s in ("ds1", "svdb"):
        out[f"cal_ece_{s}"] = metrics.ece(p_cal[st[s]], y[st[s]])
    out["ece_uncalibrated"] = metrics.ece(p_raw, y)
    if within208 is not None:
        out["F_se_within208"] = within208
    return out


def aggregate(per_seed):
    keys = [k for k in per_seed[0] if isinstance(per_seed[0][k], (int, float))]
    return {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))] for k in keys}


def save(name, agg, extra=None):
    allres = json.loads(RES.read_text()) if RES.exists() else {}
    agg = dict(agg, **(extra or {}))
    allres[name] = agg
    RES.write_text(json.dumps(allres, indent=1))


KEYS = ["score", "ds1_S_se", "svdb_S_se", "highS_S_se", "ds1_S_ppv", "svdb_S_ppv", "ds1_V_se", "svdb_V_se", "F_se",
        "af_S_false_rate", "cal_ece", "cal_ece_ds1", "cal_ece_svdb", "cal_classwise_ece", "cal_brier", "cal_logloss",
        "capture@0.7", "review@0.7", "S_to_V"]


def show(name, agg):
    print(name, {k: round(agg[k][0], 4) for k in KEYS if k in agg}, flush=True)
