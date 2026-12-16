"""Round-2 final evaluation of the frozen model. Run ONCE per benchmark; nothing is tuned here.

  incart : St Petersburg INCART 12-lead DB, lead II, 75 records (32 patients). Reserved before
           round-2 development; first and only look.
  ds2    : MIT-BIH DS2 (22 patients). Historical holdout, inspected in round 1; this is its 3rd look.

Compared on the same reference beats: round-2 model, round-1 model (models/round1), baselines
B1r (LR on RR) and B2r (LR on RR + morphology) fit on the same 100 development patients, and B0
(all normal). Also: record-bootstrap CIs, per-record S/V recall, high-S and AF strata, PR curves,
calibration, triage capture vs review workload, end-to-end with the QRS detector.

Usage: python -m scripts.final_eval_r2 incart|ds2
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import wfdb
from sklearn.metrics import average_precision_score, precision_recall_curve

from rhythmcheck import data, dsp, features, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts.evaluate import plot_confusion, summary
from scripts.experiments_r2 import load_pool

FIG = Path("results/figures")
AF = ("AFIB", "AFL")


def records(bench):
    if bench == "incart":
        return Path("data/incartdb"), sorted(p.stem for p in Path("data/incartdb").glob("*.hea")), lambda s: 1000 + int(s[1:])
    if bench == "smoke":  # code-path check on 3 *training* records; numbers meaningless
        return Path("data/mitdb"), ["201", "208", "232"][:2] + ["209"], int
    return Path("data/mitdb"), [str(r) for r in data.DS2], int


def main(bench):
    root, recs, rid = records(bench)
    model, old = Predictor.load("models"), Predictor.load("models/round1")
    raw_model = Predictor.load("models"); raw_model.T = 1.0
    _, Xd, yd, _, _ = load_pool()  # baselines see exactly the model's training patients
    base = {"B1r_lr_rr": (M.fit_lr(Xd[:, M.FEATURE_SETS["rr"]], yd), "rr"),
            "B2r_lr_rr_morph": (M.fit_lr(Xd[:, M.FEATURE_SETS["rr_morph"]], yd), "rr_morph")}
    acc = {k: [] for k in ["y", "rec", "rhythm", "p", "p_raw", "p_old", "e2e_y", "e2e_p", "e2e_rec", *base]}
    det_stats, other_symbols, t0 = [], Counter(), time.time()
    for rec in recs:
        raw, fs, lead, samples, y, rhythm = data.load_annotated(root / rec)
        other_symbols.update(s for s in wfdb.rdann(str(root / rec), "atr").symbol if s not in data.AAMI and s != "+")
        sig = dsp.preprocess(raw, fs)
        s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(sig) - 1)
        w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
        X = model.inputs(f)
        acc["y"].append(y); acc["rec"].append(np.full(len(y), rid(rec))); acc["rhythm"].append(rhythm)
        acc["p"].append(model.predict_proba(w, f)); acc["p_raw"].append(raw_model.predict_proba(w, f))
        acc["p_old"].append(old.predict_proba(w, f))
        for n, (m, fs_) in base.items():
            acc[n].append(M.proba(m, X[:, M.FEATURE_SETS[fs_]]))
        det = dsp.detect_beats(sig)  # end-to-end: what the app sees
        ri, di = metrics.match_peaks(s360, det, int(0.15 * data.FS))
        if len(det):
            w2, f2 = features.extract(sig, det)
            acc["e2e_p"].append(model.predict_proba(w2, f2)[di]); acc["e2e_y"].append(y[ri])
            acc["e2e_rec"].append(np.full(len(ri), rid(rec)))
        det_stats.append((len(s360), len(det), len(ri)))
    a = {k: np.concatenate(v) for k, v in acc.items()}
    y, rec, p = a["y"], a["rec"], a["p"]
    print(f"{bench}: {len(recs)} records, {len(y)} beats, classes {np.bincount(y, minlength=5).tolist()}, "
          f"non-AAMI symbols {dict(other_symbols)} ({time.time() - t0:.0f}s)")

    out = {"benchmark": bench, "records": len(recs), "class_counts": np.bincount(y, minlength=5).tolist(),
           "excluded_annotation_symbols": dict(other_symbols), "tau": model.tau, "T": model.T,
           "models": {}}
    b0 = np.zeros_like(p); b0[:, 0] = 1
    for name, probs in [("round2", p), ("round1", a["p_old"]), *[(n, a[n]) for n in base], ("B0_all_normal", b0)]:
        out["models"][name] = summary(y, probs, rec, name)
    out["ece_before_temperature"] = metrics.ece(a["p_raw"], y)
    out["ece_after_temperature"] = metrics.ece(p, y)
    pred, conf = p.argmax(1), p.max(1)
    abn = np.isin(y, [1, 2, 3])

    def triage(tau):
        flag = (pred != 0) | (conf < tau)
        return {"tau": float(tau), "capture_SVF": float(flag[abn].mean()), "capture_S": float(flag[y == 1].mean()),
                "capture_V": float(flag[y == 2].mean()), "review_fraction": float(flag.mean())}
    out["triage_at_frozen_tau"] = triage(model.tau)
    out["triage_curve"] = [triage(t) for t in np.round(np.arange(0.3, 1.0, 0.05), 2)]

    s_frac = {r: (y[rec == r] == 1).mean() for r in np.unique(rec)}
    hi = np.isin(rec, [r for r, v in s_frac.items() if v >= 0.2])
    out["highS_records"] = [int(r) for r, v in s_frac.items() if v >= 0.2]
    out["highS_S_se"] = float((pred[hi & (y == 1)] == 1).mean()) if (hi & (y == 1)).any() else None
    out["notS_highS_S_se"] = float((pred[~hi & (y == 1)] == 1).mean())
    af = np.isin(a["rhythm"], AF)
    out["af_beats"] = int(af.sum())
    out["af_S_false_rate"] = float((pred[af & (y != 1)] == 1).mean()) if af.any() else None
    out["af_S_false_rate_round1"] = float((a["p_old"].argmax(1)[af & (y != 1)] == 1).mean()) if af.any() else None
    fp = (pred == 1) & (y != 1)
    out["S_false_alarms_top_records"] = Counter(rec[fp].tolist()).most_common(6)

    e = np.array(det_stats)
    out["detector"] = {"se": float(e[:, 2].sum() / e[:, 0].sum()), "ppv": float(e[:, 2].sum() / max(1, e[:, 1].sum()))}
    r = metrics.per_class(a["e2e_y"], a["e2e_p"].argmax(1))
    out["end_to_end"] = {"S_se": r["S"]["se"], "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"], "V_ppv": r["V"]["ppv"],
                         "macro_f1_NSV": r["macro_f1_NSV"]}

    FIG.mkdir(parents=True, exist_ok=True)
    plot_confusion(out["models"]["round2"]["confusion"], f"Round-2 model on {bench} (reference beats)",
                   FIG / f"r2_{bench}_confusion.png")
    fig, ax = plt.subplots(1, 2, figsize=(8, 3.6))
    out["average_precision"] = {}
    for k, (c, lab) in enumerate([(1, "S"), (2, "V")]):
        for name, probs in [("round2", p), ("round1", a["p_old"]), ("B2r", a["B2r_lr_rr_morph"])]:
            pr, rc, _ = precision_recall_curve(y == c, probs[:, c])
            ap = float(average_precision_score(y == c, probs[:, c]))
            out["average_precision"][f"{name}_{lab}"] = ap
            ax[k].plot(rc, pr, label=f"{name} AP {ap:.2f}")
        ax[k].set_xlabel("recall"); ax[k].set_ylabel("precision"); ax[k].set_title(f"{lab} beats, {bench}", fontsize=9)
        ax[k].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(FIG / f"r2_{bench}_pr.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(4.2, 4))
    ax.plot([0, 1], [0, 1], "k--", lw=1)
    for probs, lab in [(a["p_raw"], "before temperature"), (p, "after temperature")]:
        rows = metrics.reliability(probs, y)
        ax.plot([q["conf"] for q in rows], [q["acc"] for q in rows], "o-", label=lab)
    ax.set_xlabel("mean confidence"); ax.set_ylabel("accuracy"); ax.legend(fontsize=8)
    ax.set_title(f"Reliability, round-2 model, {bench}", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / f"r2_{bench}_reliability.png", dpi=130); plt.close(fig)

    keys = ["triage_at_frozen_tau", "highS_records", "highS_S_se", "notS_highS_S_se", "af_beats", "af_S_false_rate",
            "af_S_false_rate_round1", "detector", "end_to_end", "ece_before_temperature", "ece_after_temperature",
            "S_false_alarms_top_records"]
    for k in keys:
        print(k, out[k])
    Path(f"results/final_r2_{bench}.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main(sys.argv[1])
