"""External test: frozen model on the MIT-BIH Supraventricular Arrhythmia Database (svdb).

78 half-hour records, 128 Hz, unspecified ECG lead (first channel used), rich in S beats, from
different patients than MIT-BIH Arrhythmia. Nothing is tuned here. Baselines refit on DS1.
Download first: python scripts/download_data.py --external
"""
import json
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data, dsp, features, metrics, model as M
from rhythmcheck.pipeline import Predictor


def main():
    recs = sorted(p.stem for p in Path("data/svdb").glob("*.hea"))
    pred = Predictor.load("models")
    d = np.load("data/cache/beats.npz")
    tr = np.isin(d["rec"], data.DS1)
    base = {n: M.fit_lr(d["feat"][tr][:, M.FEATURE_SETS[fs]], d["y"][tr]) for n, fs in
            [("B1_lr_rr", "rr"), ("B2_lr_rr_morph", "rr_morph")]}
    Y, P, B, R, E = [], [], {n: [] for n in base}, [], []
    for rec in recs:
        r = wfdb.rdrecord(f"data/svdb/{rec}")
        a = wfdb.rdann(f"data/svdb/{rec}", "atr")
        keep = [i for i, s in enumerate(a.symbol) if s in data.AAMI]
        y = np.array([data.AAMI[a.symbol[i]] for i in keep])
        s360 = (np.asarray(a.sample)[keep] * data.FS / r.fs).round().astype(int)
        sig = dsp.preprocess(r.p_signal[:, 0], r.fs)
        rr = dsp.refine_peaks(sig, np.clip(s360, 0, len(sig) - 1))
        w, f = features.extract(sig, rr)
        Y.append(y); P.append(pred.predict_proba(w, f)); R.append(np.full(len(y), int(rec)))
        for n, m in base.items():
            B[n].append(M.proba(m, f[:, M.FEATURE_SETS["rr" if n == "B1_lr_rr" else "rr_morph"]]))
        det = dsp.detect_beats(sig)
        ri, _ = metrics.match_peaks(s360, det, int(0.15 * data.FS))
        E.append((len(s360), len(det), len(ri)))
    y, p = np.concatenate(Y), np.concatenate(P)
    out = {"records": len(recs), "class_counts": np.bincount(y, minlength=5).tolist()}
    for n, probs in [("model", p)] + [(n, np.concatenate(v)) for n, v in B.items()]:
        r = metrics.per_class(y, probs.argmax(1))
        out[n] = {"S_se": r["S"]["se"], "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"], "V_ppv": r["V"]["ppv"],
                  "macro_f1_NSV": r["macro_f1_NSV"], "accuracy": r["accuracy"], "ece": metrics.ece(probs, y),
                  "confusion": r["confusion"]}
        print(n, {k: round(v, 3) for k, v in out[n].items() if k != "confusion"})
    flag = (p.argmax(1) != 0) | (p.max(1) < pred.tau)
    out["triage"] = {"capture_abnormal": float(flag[np.isin(y, [1, 2, 3])].mean()),
                     "capture_S": float(flag[y == 1].mean()), "review_fraction": float(flag.mean())}
    e = np.array(E)
    out["detector"] = {"se": float(e[:, 2].sum() / e[:, 0].sum()), "ppv": float(e[:, 2].sum() / e[:, 1].sum())}
    print(out["triage"], out["detector"], out["class_counts"])
    Path("results/external_svdb.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
