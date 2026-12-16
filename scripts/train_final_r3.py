"""Round 3: fit the selected LightGBM config on all 100 development patients, pair it with the
unchanged round-2 CNN (C2), fit the display calibrator (vector scaling, D5) and the review threshold
on development OOF predictions, save to models/. The round-2 model is copied to models/round2/ first.
No locked benchmark is read.

Usage: python -m scripts.train_final_r3 LGBM_CONFIG ENSEMBLE_OOF_NAME
  e.g. python -m scripts.train_final_r3 A2_lgbm_all_ctxrr E3_A2_lgbm_all_ctxrr+C2_cnn_rhythmaf_pool
"""
import shutil
import sys
from pathlib import Path

import numpy as np

from rhythmcheck import features as F, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r3 as R3
from scripts.calib_r3 import decision_ece, review_at_capture
from scripts.r3_common import crossfit, fit_vector, folds_for


def main(cfg, oof_name):
    kind, fs, blocks = R3.CONFIGS[cfg]
    assert kind == "lgbm" and blocks == ["CTXrr"], "serving supports the CTXrr block only"
    r2 = Path("models/round2")
    if not r2.exists():
        r2.mkdir()
        for f in ("predictor.json", "lgbm.txt", "cnn.npz", "af_lgbm.txt"):
            shutil.copy2(Path("models", f), r2 / f)
    pred = Predictor.load(r2)  # unchanged C2 CNN + AF model, round-2 settings
    assert pred.meta["configs"] == ["R6_lgbm_allrhythmaf_pool", "C2_cnn_rhythmaf_pool"]

    W, X, y, rec, _ = R3.build()
    cols = R3.cols(fs, blocks)
    pred.feature_set, pred.ctx = fs, True
    pred.lgbm = M.fit_lgbm(X[:, cols], y, 1.0, seed=0)

    P = R3.load_oof(oof_name)  # (3 seeds, n, K) dev OOF of the ensemble
    p = P.mean(0)
    pred.T = M.fit_temperature(p, y)
    vec = fit_vector(p, y)
    taus, rows = [], []
    for s in range(3):
        pc = crossfit(P[s], y, folds_for(s, X, y, rec), fit_vector)
        pr = P[s].argmax(1)
        tau, rev, cap = review_at_capture(pc[np.arange(len(y)), pr], pr, y)
        taus.append(tau)
        rows.append({"seed": s, "tau_cap90": tau, "review": rev, "capture": cap, "decision_ece": decision_ece(pc, pr, y)})
    pred.tau = max(taus)  # conservative: >= 90 % capture in every seed
    pred.meta = {"configs": [cfg, "C2_cnn_rhythmaf_pool"], "round": 3,
                 "trained_on": "DS1 + svdb (100 development patients)",
                 "records": sorted(int(r) for r in np.unique(rec)),
                 "decision": "argmax of the mean of the class-balanced members (raw, before T)",
                 "vector": list(vec.ab), "vector_fit": "vector scaling on dev OOF ensemble means (D5)",
                 "tau_rule": "review if decision != N or shown p[decision] < tau; tau = max over seeds of the "
                             "smallest tau with cross-fitted dev-OOF capture(S,V,F) >= 0.90",
                 "oof_per_seed": rows, "oof_ece_raw": metrics.ece(p, y),
                 "af_model": "af_lgbm.txt (afdb, RR only)", "cnn": "round-2 C2 weights, unchanged",
                 "ctx_features": F.CTXRR_NAMES}
    Path("models/lgbm.txt").unlink(missing_ok=True)
    pred.save("models")

    # serving check: reload as the app does. Served inputs (from the 72 extract() features) must
    # reproduce the training matrix, so served probabilities equal the in-memory model's on it.
    back = Predictor.load("models")
    for r in (101, 208, 865, 230):
        i = rec == r
        served = back.inputs(X[i][:, :len(F.FEATURE_NAMES)])
        assert np.abs(served[:, back.lgbm_cols()] - X[i][:, cols]).max() < 1e-5, r
        assert np.abs(M.proba(back.lgbm, served[:, back.lgbm_cols()]) - M.proba(pred.lgbm, X[i][:, cols])).max() < 1e-6, r
        d, shown = back.predict(W[i], X[i][:, :len(F.FEATURE_NAMES)])
        assert np.allclose(shown.sum(1), 1) and (d == back.predict_proba(W[i], X[i][:, :len(F.FEATURE_NAMES)]).argmax(1)).all(), r
    print("T", round(pred.T, 3), "tau", pred.tau, "per seed", rows)


if __name__ == "__main__":
    main(*sys.argv[1:])
