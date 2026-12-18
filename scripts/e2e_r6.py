"""Round-6 Track E: end-to-end error attribution for the deployed S2 (development NH / LONG only).

Each reference S or V beat is assigned to exactly one outcome of the deployed pipeline:
  detected+correct | missed by detector | fiducial (correct at reference position, wrong at detector position)
  | classifier (wrong at reference position too)
Each end-to-end false S/V call is attributed to: extra detection (no reference beat) | matched beat of another
class called S/V at the detector position although correct at the reference position (fiducial) | also wrong
at the reference position (classifier). NH split by expert quality stratum.
Writes results/r6/e2e_attribution_r6.json. Usage: python -m scripts.e2e_r6
"""
import json
from pathlib import Path

import numpy as np

from rhythmcheck import model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r4 as R4
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r6 import SPECS, blocks, core, lcols


def attribute(y, pr_ref, pr_det, mref, mdet, n_det, mask_ref, mask_det):
    det_of = np.full(len(y), -1); det_of[mref] = mdet
    ref_of = np.full(n_det, -1); ref_of[mdet] = mref
    out = {}
    for c, nm in ((1, "S"), (2, "V")):
        i = np.flatnonzero((y == c) & mask_ref)
        d = det_of[i]
        miss = d < 0
        ok_det = ~miss & (pr_det[np.maximum(d, 0)] == c)
        ok_ref = pr_ref[i] == c
        out[f"{nm}_ref_beats"] = int(len(i))
        out[f"{nm}_missed_detector"] = int(miss.sum())
        out[f"{nm}_correct_e2e"] = int(ok_det.sum())
        out[f"{nm}_fiducial_loss"] = int((~miss & ~ok_det & ok_ref).sum())
        out[f"{nm}_classifier_loss"] = int((~miss & ~ok_det & ~ok_ref).sum())
        out[f"{nm}_fiducial_gain"] = int((~miss & ok_det & ~ok_ref).sum())
        calls = np.flatnonzero((pr_det == c) & mask_det)
        r = ref_of[calls]
        extra = r < 0
        rr = np.maximum(r, 0)
        wrong = ~extra & (y[rr] != c)
        out[f"{nm}_false_calls_extra_detection"] = int(extra.sum())
        out[f"{nm}_false_calls_fiducial"] = int((wrong & (pr_ref[rr] == y[rr])).sum())
        out[f"{nm}_false_calls_classifier"] = int((wrong & (pr_ref[rr] != y[rr])).sum())
    return out


def main():
    spec = SPECS["S2"]
    pred = Predictor.load("models")
    W, X, Xa, _, y, rec, _ = core(spec)
    c = lcols(X.shape[1], Xa.shape[1] - X.shape[1])
    b = M.fit_lgbm(Xa[:, c], y, 1.0, 0)
    del W
    res = {}
    for db in ("nh", "long"):
        d = load_ext(db)
        Xr, cr = R4._ext_inputs(db, "ref", pred, pred.cnn)
        Xd, cd = R4._ext_inputs(db, "det", pred, pred.cnn)
        gr = d["unit"].astype(np.int64) * 10**9 + d["strip"]
        gd = d["det_unit"].astype(np.int64) * 10**9 + d["det_strip"]
        ce = lcols(Xr.shape[1], Xa.shape[1] - X.shape[1])
        Xr = np.column_stack([Xr, blocks(spec, d["ref_wave"], d["ref_feat"], gr)])
        Xd = np.column_stack([Xd, blocks(spec, d["det_wave"], d["det_feat"], gd)])
        pr_ref = ((M.proba(b, Xr[:, ce]) + cr) / 2).argmax(1)
        pr_det = ((M.proba(b, Xd[:, ce]) + cd) / 2).argmax(1)
        y_ = d["sym"].astype(int)
        if db == "nh":
            sq = dict(zip(d["strip"], d["qual"]))
            qd = np.array([sq.get(s, 9) for s in d["det_strip"]])
            for q, nm in ((0, "clean"), (1, "N1"), (2, "N2")):
                res[f"nh_{nm}"] = attribute(y_, pr_ref, pr_det, d["match_ref"], d["match_det"], len(pr_det), d["qual"] == q, qd == q)
        else:
            res["long"] = attribute(y_, pr_ref, pr_det, d["match_ref"], d["match_det"], len(pr_det), np.ones(len(y_), bool), np.ones(len(pr_det), bool))
    Path("results/r6/e2e_attribution_r6.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
