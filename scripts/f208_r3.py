"""Round-3 F1(b): within-patient temporal F check on record 208 (holds 373 of the 438 dev F beats).

Train on all other dev patients + the first half (by time) of record 208; test on the second half.
This measures whether a model *can* learn fusion beats when it has seen them, which patient-grouped
CV cannot measure. It is not a patient-independent estimate. Members are averaged as in the
ensemble. Dev data only.

Usage: python -m scripts.f208_r3 MEMBER [MEMBER ...]   (members: names in experiments_r2/r3 CONFIGS)
"""
import json
import sys

import numpy as np

from rhythmcheck import metrics, model as M
from scripts import experiments_r2 as R2, experiments_r3 as R3
from scripts.r3_common import RES


def spec(name):
    if name in R3.CONFIGS:
        kind, fs, blocks = R3.CONFIGS[name]
        return kind, R3.cols(fs, blocks)
    kind, fs, _ = R2.CONFIGS[name]
    return kind, (M.CNN_SIDE if fs == "cnn_side" else M.FEATURE_SETS[fs])


def main(members):
    W, X, y, rec, _ = R3.build()
    i208 = np.where(rec == 208)[0]
    half = i208[len(i208) // 2]
    tr = np.where((rec != 208) | (np.arange(len(y)) < half))[0]
    te = np.where((rec == 208) & (np.arange(len(y)) >= half))[0]
    print(f"208: train-half F {int((y[i208] == 3).sum() - (y[te] == 3).sum())}, test-half F {int((y[te] == 3).sum())}, "
          f"test beats {len(te)}", flush=True)
    rows = []
    for seed in range(3):
        p = np.mean([R3.fit_predict(*spec(m), seed, W, X, y, tr, te) for m in members], 0)
        r = metrics.per_class(y[te], p.argmax(1))
        rows.append([r["F"]["se"], r["F"]["ppv"], r["V"]["se"]])
    m = np.mean(rows, 0)
    name = "F208_" + "+".join(members)
    out = json.loads(RES.read_text()) if RES.exists() else {}
    out[name] = {"F_se_within208": [float(m[0]), float(np.std([r[0] for r in rows]))], "F_ppv_within208": [float(m[1]), 0.0],
                 "V_se_within208": [float(m[2]), 0.0], "per_seed": rows}
    RES.write_text(json.dumps(out, indent=1))
    print(name, "F se/ppv, V se:", np.round(m, 4).tolist(), "per seed F se", [round(r[0], 4) for r in rows])


if __name__ == "__main__":
    main(sys.argv[1:])
