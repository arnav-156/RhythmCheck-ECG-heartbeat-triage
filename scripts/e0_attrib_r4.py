"""Round-4 E0: pipeline error attribution on development-external strata (NH, LONG) for a frozen model.

Both strata are external to the 100 CORE training patients, so the deployed round-3 model (B4) is scored
out of sample. Two modes on the same signals:
  ref : the classifier on reference beat positions (refined), as all earlier tables;
  e2e : the app's own detector, then the classifier on detected beats.
Every e2e error is attributed to exactly one cause:
  missed        reference beat with no detection within 0.15 s
  extra         detection with no reference beat (scored as its predicted class)
  context       matched beat, correct in ref mode, wrong in e2e mode (detector changed its RR/context)
  location      matched beat, |offset| > 50 ms, correct in ref, wrong in e2e (subset reported separately)
  classifier    matched beat, wrong in both modes (detector not to blame)
Also: false S / false V sources, review capture in both modes, confidence (decision-ECE) per mode.

Usage: python -m scripts.e0_attrib_r4 [model_dir=models] [--tag B4]
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from rhythmcheck import data
from rhythmcheck.pipeline import Predictor
from scripts.devext_r4 import load


def decision_ece(conf, ok, n_bins=15):
    e = 0.0
    for lo, hi in zip(np.linspace(0, 1, n_bins + 1)[:-1], np.linspace(0, 1, n_bins + 1)[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(ok[m].mean() - conf[m].mean())
    return float(e)


def predict_units(m, d, which):
    """Predict per unit and per strip (the app sees one upload at a time = one strip / record)."""
    key_s = "strip" if which == "ref" else "det_strip"
    W, F = d[f"{which}_wave"], d[f"{which}_feat"]
    pred, p = np.zeros(len(W), int), np.zeros((len(W), 5), np.float32)
    ids = d["unit" if which == "ref" else "det_unit"].astype(np.int64) * 10**9 + d[key_s]
    for u in np.unique(ids):
        i = np.flatnonzero(ids == u)
        pr, pp = m.predict(W[i].astype(np.float32), F[i])
        pred[i], p[i] = pr, pp
    return pred, p


def nsv_metrics(y, pr, valid):
    y, pr = y[valid], pr[valid]
    out = {}
    for c, n in ((1, "S"), (2, "V")):
        tp = int(((y == c) & (pr == c)).sum())
        out[f"{n}_se"] = tp / max(1, int((y == c).sum()))
        out[f"{n}_ppv"] = tp / max(1, int((pr == c).sum()))
        out[f"{n}_support"] = int((y == c).sum())
    return out


def attribute(db, m, tag):
    d = load(db)
    y = d["sym"].astype(int)
    # NH: 'A' (sym 1) unreliable -> excluded from class metrics (amendment A-NH); quality N2 reported apart
    cls_ok = (y != 1) if db == "nh" else (y != 4)
    pr_ref, p_ref = predict_units(m, d, "ref")
    pr_det, p_det = predict_units(m, d, "det")
    ri, di = d["match_ref"], d["match_det"]
    matched_ref = np.zeros(len(y), bool); matched_ref[ri] = True
    matched_det = np.zeros(len(pr_det), bool); matched_det[di] = True
    det_y = np.full(len(pr_det), -1); det_y[di] = y[ri]
    off_ms = np.full(len(pr_det), np.nan); off_ms[di] = (d["det_s"][di] - d["ref_s"][ri]) * 1000 / data.FS
    pr_e2e_on_ref = np.full(len(y), -1); pr_e2e_on_ref[ri] = pr_det[di]
    res = {"db": db, "model": tag, "beats": int(len(y)), "detections": int(len(pr_det)),
           "units": int(len(np.unique(d["unit"])))}
    strata = {"all": np.ones(len(y), bool)}
    if db == "nh":
        strata = {"clean": d["qual"] == 0, "N1": d["qual"] == 1, "N2": d["qual"] == 2, "clean+N1": d["qual"] <= 1}
    det_qual = np.full(len(pr_det), -1); det_qual[di] = d["qual"][ri]
    if db == "nh":  # extra detections inherit their strip's quality class
        sq = dict(zip(d["strip"], d["qual"]))
        det_qual = np.array([sq.get(s, -1) for s in d["det_strip"]])
    for sname, smask in strata.items():
        dmask = np.ones(len(pr_det), bool) if db != "nh" else {"clean": det_qual == 0, "N1": det_qual == 1,
                                                                 "N2": det_qual == 2, "clean+N1": (det_qual >= 0) & (det_qual <= 1)}[sname]
        v = smask & cls_ok
        r = {"detector_se": float(matched_ref[smask].mean()), "detector_ppv": float(matched_det[dmask].mean()) if dmask.any() else None,
             "ref_mode": nsv_metrics(y, pr_ref, v)}
        # e2e: matched beats use their detected-beat prediction; extras count as false positives of their class
        e2e_pred_ref = np.where(matched_ref, pr_e2e_on_ref, -1)
        e = nsv_metrics(y, e2e_pred_ref, v)
        extra = dmask & ~matched_det
        for c, n in ((1, "S"), (2, "V")):
            tp = e[f"{n}_se"] * e[f"{n}_support"]
            called = int(((e2e_pred_ref == c) & v).sum()) + int((pr_det[extra] == c).sum())
            e[f"{n}_ppv"] = tp / max(1, called)
        r["e2e_mode"] = e
        # attribution of e2e errors on valid reference beats + extras
        cause = Counter()
        wrong_ref = pr_ref != y
        for i in np.flatnonzero(v):
            if not matched_ref[i]:
                cause["missed_" + data.CLASSES[y[i]]] += 1
            elif pr_e2e_on_ref[i] != y[i]:
                if wrong_ref[i]:
                    cause["classifier"] += 1
                else:
                    cause["context_or_location"] += 1
        cause.update({f"extra_called_{data.CLASSES[c]}": int((pr_det[extra] == c).sum()) for c in range(5)})
        # false S / V sources
        for c, n in ((1, "S"), (2, "V")):
            fp_extra = int((pr_det[extra] == c).sum())
            fp_ctx = int((v & matched_ref & (pr_e2e_on_ref == c) & (y != c) & (pr_ref != c)).sum())
            fp_cls = int((v & matched_ref & (pr_e2e_on_ref == c) & (y != c) & (pr_ref == c)).sum())
            r[f"false_{n}_sources"] = {"extra_detection": fp_extra, "context_change": fp_ctx, "classifier": fp_cls}
        # location: matched pairs offset > 50 ms
        mm = dmask & matched_det
        r["offset_ms_pct"] = np.nanpercentile(np.abs(off_ms[mm]), [50, 90, 99]).round(1).tolist() if mm.any() else None
        r["errors"] = dict(cause)
        # confidence / review in both modes (N/V/S valid beats)
        for mode, pr, p in (("ref", pr_ref, p_ref),):
            conf = p[np.arange(len(pr)), pr]
            r[f"decision_ece_{mode}"] = decision_ece(conf[v], (pr == y)[v])
            flag = (pr != 0) | (conf < m.tau)
            abn = v & np.isin(y, [1, 2, 3])
            r[f"review_{mode}"] = {"capture": float(flag[abn].mean()) if abn.any() else None, "workload": float(flag[v].mean())}
        confd = p_det[np.arange(len(pr_det)), pr_det]
        flagd = (pr_det != 0) | (confd < m.tau)
        abn_d = dmask & matched_det & np.isin(det_y, [1, 2, 3]) & ((det_y != 1) if db == "nh" else True)
        r["review_e2e"] = {"capture": float(flagd[abn_d].mean()) if abn_d.any() else None, "workload": float(flagd[dmask].mean())}
        # AF false S (NH: N-labelled beats in AF strips; LONG: AFIB/AFL rhythm)
        afm = v & d["af"] & (y == 0)
        r["af_false_S_ref"] = float((pr_ref[afm] == 1).mean()) if afm.any() else None
        r["af_beats_N"] = int(afm.sum())
        res[sname] = r
    # per-unit V recall (ref mode), units with >= 10 V
    pu = {}
    for u in np.unique(d["unit"]):
        i = (d["unit"] == u) & (y == 2)
        if i.sum() >= 10:
            pu[int(u)] = {"V": int(i.sum()), "V_se_ref": float((pr_ref[i] == 2).mean()),
                          "V_se_e2e": float((pr_e2e_on_ref[i] == 2).mean())}
    res["per_unit_V"] = pu
    return res, (pr_ref, p_ref, pr_det, p_det)


def main():
    mdir = sys.argv[1] if len(sys.argv) > 1 else "models"
    tag = sys.argv[2] if len(sys.argv) > 2 else "B4"
    m = Predictor.load(mdir)
    out = {}
    for db in ("nh", "long"):
        out[db], preds = attribute(db, m, tag)
        np.savez_compressed(f"results/oof_r4/e0_{tag}_{db}.npz", pr_ref=preds[0], p_ref=preds[1], pr_det=preds[2], p_det=preds[3])
    Path(f"results/e0_{tag}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1)[:6000])


if __name__ == "__main__":
    Path("results/oof_r4").mkdir(parents=True, exist_ok=True)
    main()
