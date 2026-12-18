"""Round 5: export the candidate accepted by the frozen rule (S2_pdev = B4 LightGBM + ATR + PDEV blocks),
paired with the unchanged round-2 C2 CNN and AF model. Display calibrator (vector scaling) and review
threshold tau are fitted on S2's development OOF exactly as round 3 did. The round-3 model is archived to
models/round3/ first (never overwritten). No locked benchmark is read.

Usage: python -m scripts.train_final_r5
"""
import shutil
from pathlib import Path

import numpy as np

from rhythmcheck import features as F, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r4 as R4, experiments_r5 as R5
from scripts.calib_r3 import decision_ece, review_at_capture
from scripts.r3_common import crossfit, fit_vector, folds_for

NAME = "S2_pdev"


def main():
    r3 = Path("models/round3")
    if not r3.exists():
        r3.mkdir()
        for f in ("predictor.json", "lgbm.txt", "cnn.npz", "af_lgbm.txt"):
            shutil.copy2(Path("models", f), r3 / f)
    pred = Predictor.load(r3)
    assert pred.meta["round"] == 3 and pred.meta["configs"] == ["A2_lgbm_all_ctxrr", "C2_cnn_rhythmaf_pool"]

    W, X, y, rec, _ = R4.build("ref")
    Xa = np.column_stack([X, R5._pdev_block(W, X, rec)])
    cols = R4.cols(R5.BASE) + R4.BLOCKS["ATR"] + [X.shape[1], X.shape[1] + 1]  # as experiments_r5.s2
    pred.blocks = ["ATR", "PDEV"]
    pred.lgbm = M.fit_lgbm(Xa[:, cols], y, 1.0, seed=0)

    P = np.load(R5.OOF / f"E_{NAME}.npy")  # (3 seeds, n, K) dev OOF of the ensemble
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
    pred.tau = max(taus)
    pred.meta = {"configs": [NAME + " (A2_lgbm_all_ctxrr + ATR + PDEV)", "C2_cnn_rhythmaf_pool"], "round": 5,
                 "trained_on": "DS1 + svdb (100 development patients)",
                 "records": sorted(int(r) for r in np.unique(rec)),
                 "decision": "argmax of the mean of the class-balanced members (raw, before T)",
                 "vector": list(vec.ab), "vector_fit": "vector scaling on dev OOF ensemble means (D5)",
                 "tau_rule": "review if decision != N or shown p[decision] < tau; tau = max over seeds of the "
                             "smallest tau with cross-fitted dev-OOF capture(S,V,F) >= 0.90",
                 "oof_per_seed": rows, "oof_ece_raw": metrics.ece(p, y),
                 "af_model": "af_lgbm.txt (afdb, RR only)", "cnn": "round-2 C2 weights, unchanged",
                 "ctx_features": F.CTXRR_NAMES, "block_features": F.ATR_NAMES + F.PDEV_NAMES,
                 "selection": "ROUND5_PROTOCOL.md frozen rule, option 1 (results/selection_r5.json)"}
    pred.save("models")

    # serving parity: reload as the app does; served inputs (72 extract() features + windows of one
    # segment) must reproduce the training matrix and probabilities.
    back = Predictor.load("models")
    for r in (101, 208, 865, 230):
        i = rec == r
        served = back.inputs(X[i][:, :len(F.FEATURE_NAMES)], W[i])
        assert np.abs(served[:, back.lgbm_cols()] - Xa[i][:, cols]).max() < 1e-5, r
        assert np.abs(M.proba(back.lgbm, served[:, back.lgbm_cols()]) - M.proba(pred.lgbm, Xa[i][:, cols])).max() < 1e-6, r
        d, shown = back.predict(W[i], X[i][:, :len(F.FEATURE_NAMES)])
        assert np.allclose(shown.sum(1), 1) and (d == back.predict_proba(W[i], X[i][:, :len(F.FEATURE_NAMES)]).argmax(1)).all(), r
    print("T", round(pred.T, 3), "tau", pred.tau, "per seed", rows)


if __name__ == "__main__":
    main()
