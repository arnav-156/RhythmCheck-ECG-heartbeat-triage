"""Fit the selected model on all of DS1, set temperature and review threshold from DS1
out-of-fold predictions (held-out patients), save to models/. DS2 is not used.

Usage: python scripts/train_final.py --kind lgbm|cnn|ensemble --lgbm-config B_lgbm_all --cnn-config C_cnn
"""
import argparse
import json

import numpy as np

from rhythmcheck import data, metrics, model as M
from rhythmcheck.pipeline import Predictor

TARGET_CAPTURE = 0.90  # share of abnormal (S, V, F) beats the review flag must catch on DS1 OOF


def review_curve(p, y, taus):
    pred, conf = p.argmax(1), p.max(1)
    abn = np.isin(y, [1, 2, 3])
    rows = []
    for t in taus:
        flag = (pred != 0) | (conf < t)
        rows.append({"tau": float(t), "capture": float(flag[abn].mean()),
                     "review_fraction": float(flag.mean())})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True, choices=["lgbm", "cnn", "ensemble"])
    ap.add_argument("--lgbm-config", default="B_lgbm_all")
    ap.add_argument("--cnn-config", default="C_cnn")
    ap.add_argument("--cnn-seeds", type=int, default=3)
    args = ap.parse_args()
    from scripts.experiments import CONFIGS, load_ds1
    wave, feat, y, rec = load_ds1()

    oof = []
    pred = Predictor(kind=args.kind)
    if args.kind in ("lgbm", "ensemble"):
        kind, fs, power = CONFIGS[args.lgbm_config]
        assert kind in ("lgbm", "lgbm_reg"), kind
        pred.feature_set = fs
        pred.lgbm = M.fit_lgbm(feat[:, M.FEATURE_SETS[fs]], y, power, seed=0,
                               strong_reg=kind == "lgbm_reg")  # must match the CV config exactly
        oof.append(np.load(f"results/oof/{args.lgbm_config}.npy").mean(0))
    if args.kind in ("cnn", "ensemble"):
        _, _, power = CONFIGS[args.cnn_config]
        # one CNN trained on all DS1 (seed 0); OOF used for calibration is the seed-mean
        pred.cnn = M.fit_cnn(wave, feat[:, M.CNN_SIDE], y, power, seed=0)
        oof.append(np.load(f"results/oof/{args.cnn_config}.npy").mean(0))
    p = np.mean(oof, 0)
    pred.T = M.fit_temperature(p, y)
    pc = M.apply_temperature(p, pred.T)
    curve = review_curve(pc, y, np.round(np.arange(0.3, 1.0, 0.01), 2))
    ok = [r for r in curve if r["capture"] >= TARGET_CAPTURE]
    pred.tau = ok[0]["tau"] if ok else 0.99
    used = [c for c, k in [(args.lgbm_config, "lgbm"), (args.cnn_config, "cnn")] if args.kind in (k, "ensemble")]
    pred.meta = {"configs": used, "trained_on": "DS1",
                 "records": data.DS1, "oof_ece_raw": metrics.ece(p, y),
                 "oof_ece_temp": metrics.ece(pc, y), "tau_rule": f"min tau with DS1-OOF capture >= {TARGET_CAPTURE}",
                 "oof_review_curve": curve}
    pred.save("models")
    print({k: v for k, v in pred.meta.items() if k not in ("oof_review_curve", "records")},
          "T=", round(pred.T, 3), "tau=", pred.tau)
    for r in curve[::5]:
        print(r)


if __name__ == "__main__":
    main()
