"""Round 2: fit the selected config on all 100 development patients (DS1 + svdb), set temperature
and review threshold from the dev OOF predictions, save to models/. DS2 and INCART are not used.

Usage: python -m scripts.train_final_r2 CONFIG [CONFIG ...]   (several = ensemble)
"""
import shutil
import sys
from pathlib import Path

import numpy as np

from rhythmcheck import metrics, model as M
import lightgbm as lgb

from rhythmcheck.pipeline import Predictor
from scripts.experiments_r2 import CONFIGS, load_pool
from scripts.train_final import TARGET_CAPTURE, review_curve


def main(names):
    W, X, y, rec, _ = load_pool()
    pred = Predictor(kind="ensemble" if len(names) > 1 else CONFIGS[names[0]][0].split("_")[0], use_af=True)
    pred.af = lgb.Booster(model_file="models/af_lgbm.txt")
    for n in names:
        kind, fs, train = CONFIGS[n]
        assert train == "pool", n
        if kind in ("lgbm", "lgbm_reg"):
            pred.feature_set = fs
            pred.lgbm = M.fit_lgbm(X[:, M.FEATURE_SETS[fs]], y, 1.0, seed=0, strong_reg=kind == "lgbm_reg")
        elif kind == "cnn":
            pred.cnn_side = fs
            cols = M.CNN_SIDE if fs == "cnn_side" else M.FEATURE_SETS[fs]
            keep = (y != 0) | (np.random.default_rng(0).random(len(y)) < 0.3)  # same N subsampling as CV
            pred.cnn = M.fit_cnn(W[keep], X[keep][:, cols], y[keep], 1.0, seed=0)
        else:
            raise ValueError(kind)
    p = np.mean([np.load(f"results/oof_r2/{n}.npy").mean(0) for n in names], 0)
    pred.T = M.fit_temperature(p, y)
    pc = M.apply_temperature(p, pred.T)
    curve = review_curve(pc, y, np.round(np.arange(0.3, 1.0, 0.01), 2))
    ok = [r for r in curve if r["capture"] >= TARGET_CAPTURE]
    pred.tau = ok[0]["tau"] if ok else 0.99
    pred.meta = {"configs": names, "trained_on": "DS1 + svdb (100 development patients)", "round": 2,
                 "records": sorted(int(r) for r in np.unique(rec)), "oof_ece_raw": metrics.ece(p, y),
                 "oof_ece_temp": metrics.ece(pc, y), "tau_rule": f"min tau with dev-OOF capture(S,V,F) >= {TARGET_CAPTURE}",
                 "af_model": "af_lgbm.txt (afdb, RR only)", "oof_review_curve": curve}
    if Path("models/predictor.json").exists() and not Path("models/round1").exists():
        Path("models/round1").mkdir()
        for f in ("predictor.json", "lgbm.txt", "cnn.npz"):
            if Path("models", f).exists():
                shutil.move(str(Path("models", f)), "models/round1/" + f)
    for f in ("lgbm.txt", "cnn.npz"):
        Path("models", f).unlink(missing_ok=True)
    pred.save("models")
    # serving check: reload exactly as the app does; on whole records (p_af needs beat order) the
    # served probabilities must equal the in-memory model's, which saw p_af from load_pool()
    back = Predictor.load("models")
    for r in (101, 865, 230):
        i = rec == r
        served = back.predict_proba(W[i], X[i][:, :-1])  # app passes the 72 extract() features
        direct = pred.predict_proba(W[i], X[i][:, :-1])
        assert np.abs(served - direct).max() < 1e-5, r
        assert np.abs(back.inputs(X[i][:, :-1])[:, -1] - X[i][:, -1]).max() < 1e-6, r
    print({k: v for k, v in pred.meta.items() if k not in ("oof_review_curve", "records")},
          "T=", round(pred.T, 3), "tau=", pred.tau)


if __name__ == "__main__":
    main(sys.argv[1:])
