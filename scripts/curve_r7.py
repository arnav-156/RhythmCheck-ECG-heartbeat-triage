"""Descriptive only, run after the frozen rule rejected A7/D7: NH and LONG trade-off of the event validator (seed-mean
validity) over thresholds. Never used for selection. Writes results/r7/tradeoff_validator.json"""
import json

import numpy as np

from rhythmcheck import evalr7 as E
from rhythmcheck.pipeline import Predictor
from scripts.audit_r7 import C7, RES, det_labels, hours_by_unit
from scripts.devext_r4 import load
from scripts.experiments_r7 import validity

out = {"note": "post hoc, descriptive; thresholds here were not candidates"}
for db in ("nh", "long"):
    d = load(db); y = det_labels(d); v = validity(db, d).mean(0)
    isv = np.load(C7 / f"s2_{db}.npz")["p_det"].argmax(1) == 2
    h = sum(hours_by_unit(db, d).values()); nv = (d["sym"] == 2).sum()
    for t in (0, .02, .05, .1, .2, .3, .4, .5, .7, .9):
        a = E.v_summary(y, isv & (v >= t), nv, h, (1,) if db == "nh" else ())
        out[f"{db}@{t}"] = {k: a[k] for k in ("V_recall", "V_precision", "false_V_per_h", "false_on_N_per_h", "false_on_extra_per_h")}
        print(db, t, {k: round(x, 4) for k, x in out[f"{db}@{t}"].items()})
(RES / "tradeoff_validator.json").write_text(json.dumps(out, indent=1))
