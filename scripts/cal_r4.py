"""Round-4 calibration track (CAL1, CAL2) on the baseline B4. Development data only. Decisions are unchanged
(argmax of the raw ensemble); only the displayed probabilities change.

  D0   : deployed display = vector scaling fit on CORE OOF (round-3 D5)
  CAL1 : two vector calibrators, for p_af >= 0.5 and < 0.5 (p_af is computed from the signal: deployable)
  CAL2 : D0, then per-upload prior adaptation by EM (Saerens et al. 2002) on the upload's own beats

CORE: cross-fitted per seed (calibrators fit on the other folds). NH: calibrators fit on all CORE OOF
(mean of seeds), applied to the full-CORE B4 fit (seeds 0-2) + deployed CNN, per strip.

Usage: python -m scripts.cal_r4
"""
import json
from pathlib import Path

import numpy as np

from rhythmcheck import features as F, model as M
from rhythmcheck.pipeline import Predictor
from scripts.calib_r3 import decision_ece
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r4 import OOF, _ext_inputs, build, cols
from scripts.r3_common import classwise_ece, fit_vector, folds_for

PAF = len(F.FEATURE_NAMES)  # p_af column


def cal1_fit(p, y, paf):
    hi = paf >= 0.5
    a, b = fit_vector(p[hi], y[hi]), fit_vector(p[~hi], y[~hi])
    return lambda q, pa: np.where((pa >= 0.5)[:, None], a(q), b(q))


def em_prior(p, prior, iters=50):
    """Saerens EM: re-weight calibrated posteriors to the upload's own class prior."""
    pi = prior.copy()
    for _ in range(iters):
        q = p * (pi / prior)
        q /= q.sum(1, keepdims=True)
        new = q.mean(0)
        if np.abs(new - pi).max() < 1e-6:
            break
        pi = np.clip(new, 1e-6, 1)
    return q


def cal2(p_disp, groups, prior):
    out = np.empty_like(p_disp)
    for g in np.unique(groups):
        i = groups == g
        out[i] = em_prior(p_disp[i], prior)
    return out


def metrics_of(p, pred, y, mask):
    m = mask
    return {"decision_ece": decision_ece(p[m], pred[m], y[m]), "classwise_ece": classwise_ece(p[m], y[m])[0],
            "brier": float(((p[m] - np.eye(5)[y[m]]) ** 2).sum(1).mean()),
            "logloss": float(-np.log(np.clip(p[m][np.arange(m.sum()), y[m]], 1e-12, 1)).mean())}


def main():
    W, X, y, rec, rh = build("ref")
    E = np.load(OOF / "E_B4_lgbm.npy")
    paf = X[:, PAF]
    prior = np.bincount(y, minlength=5) / len(y)
    out = {"CORE": {}, "NH": {}, "NH_AF": {}}
    rows = {k: [] for k in ("D0", "CAL1", "CAL2")}
    for s in range(3):
        f, p = folds_for(s, X, y, rec), E[s]
        pred = p.argmax(1)
        d0, c1 = np.empty_like(p), np.empty_like(p)
        for k in range(5):
            tr, te = f != k, f == k
            d0[te] = fit_vector(p[tr], y[tr])(p[te])
            c1[te] = cal1_fit(p[tr], y[tr], paf[tr])(p[te], paf[te])
        c2 = cal2(d0, rec, prior)
        for name, q in (("D0", d0), ("CAL1", c1), ("CAL2", c2)):
            r = metrics_of(q, pred, y, np.ones(len(y), bool))
            for src, msk in (("ds1", rec < 800), ("svdb", rec >= 800)):
                r[f"decision_ece_{src}"] = decision_ece(q[msk], pred[msk], y[msk])
            rows[name].append(r)
    for name, rs in rows.items():
        out["CORE"][name] = {k: float(np.mean([r[k] for r in rs])) for k in rs[0]}
    # NH: full-CORE B4 fits + deployed CNN, calibrators on all CORE OOF (as deployed)
    pm = E.mean(0)
    v0, v1 = fit_vector(pm, y), cal1_fit(pm, y, paf)
    pr = Predictor.load("models")
    d = load_ext("nh")
    Xr, cr = _ext_inputs("nh", "ref", pr, pr.cnn)
    yn = d["sym"].astype(int)
    valid = (yn != 1) & (d["qual"] <= 1)
    afm = valid & d["af"]
    nh_rows = {k: [] for k in rows}
    c = cols("B4_lgbm")
    for s in range(3):
        b = M.fit_lgbm(X[:, c], y, 1.0, s)
        raw = (M.proba(b, Xr[:, c]) + cr) / 2
        pred = raw.argmax(1)
        q0 = v0(raw)
        qs = {"D0": q0, "CAL1": v1(raw, Xr[:, PAF]), "CAL2": cal2(q0, d["strip"], prior)}
        for name, q in qs.items():
            nh_rows[name].append((metrics_of(q, pred, yn, valid), metrics_of(q, pred, yn, afm)))
    for name, rs in nh_rows.items():
        out["NH"][name] = {k: float(np.mean([r[0][k] for r in rs])) for k in rs[0][0]}
        out["NH_AF"][name] = {k: float(np.mean([r[1][k] for r in rs])) for k in rs[0][1]}
    Path("results/cal_r4.json").write_text(json.dumps(out, indent=1))
    for part in out:
        for name, r in out[part].items():
            print(part, name, {k: round(v, 4) for k, v in r.items()})


if __name__ == "__main__":
    main()
