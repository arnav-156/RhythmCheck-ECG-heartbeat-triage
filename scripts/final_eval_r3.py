"""Round-3 final evaluation on the locked benchmarks. Run ONCE per benchmark after the round-3 model
is committed (project_memory/BENCHMARK_REGISTRY.md). Nothing is tuned here.

  edb    : European ST-T DB, 90 records / 79 subjects (L1: S and V benchmark)
  ltafdb : Long-Term AF DB, 84 records (L2: AF benchmark)
  smoke  : two DEVELOPMENT records (mitdb 201, 208) to test the code path; numbers meaningless

Models compared on the same reference beats: round 3 (models/), round 2 (models/round2), round 1
(models/round1), B2r (linear, RR + morphology, fit on the 100 development patients), B0 (all N).
Lead: the shipped app's rule (MLII, else II, else channel 0). CIs resample subjects (edb: records of
one subject together; ltafdb: records, subject identity not documented).

Usage: python -m scripts.final_eval_r3 edb|ltafdb|smoke [--workers 6]
"""
import argparse
import json
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import wfdb

from rhythmcheck import data, dsp, features, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts.benchmark_r3 import subject_of

AF = ("AFIB", "AFL")
MODELS = {"round3": "models", "round2": "models/round2", "round1": "models/round1"}
_G = {}


def _init(b2r):
    _G["models"] = {k: Predictor.load(d) for k, d in MODELS.items() if Path(d, "predictor.json").exists()}
    _G["b2r"] = b2r


def _one(args):
    root, rec, db = args
    raw, fs, lead, samples, y, rhythm = data.load_annotated(root / rec)
    other = Counter(s for s in wfdb.rdann(str(root / rec), "atr").symbol if s not in data.AAMI and s != "+")
    sig = dsp.preprocess(raw, fs)
    s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(sig) - 1)
    w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
    out = {"rec": rec, "subject": subject_of(db, rec) if db != "smoke" else rec, "lead": lead, "fs": fs, "y": y,
           "rhythm": rhythm, "other": dict(other), "pred": {}, "prob": {}}
    for name, m in _G["models"].items():
        pred, p = m.predict(w, f)
        out["pred"][name], out["prob"][name] = pred.astype(np.int8), p.astype(np.float32)
    X = _G["models"]["round2"].inputs(f)
    pb = M.proba(_G["b2r"], X[:, M.FEATURE_SETS["rr_morph"]])
    out["pred"]["B2r"], out["prob"]["B2r"] = pb.argmax(1).astype(np.int8), pb.astype(np.float32)
    det = dsp.detect_beats(sig)  # end-to-end with the app's detector
    ri, di = metrics.match_peaks(s360, det, int(0.15 * data.FS))
    out["det"] = (len(s360), len(det), len(ri))
    if len(det):
        w2, f2 = features.extract(sig, det)
        out["e2e_y"], out["e2e_pred"] = y[ri], _G["models"]["round3"].predict(w2, f2)[0][di]
    else:
        out["e2e_y"], out["e2e_pred"] = np.zeros(0, int), np.zeros(0, int)
    return out


def decision_ece(p, pred, y, n_bins=15):
    conf, ok, e = p[np.arange(len(y)), pred], pred == y, 0.0
    for lo, hi in zip(np.linspace(0, 1, n_bins + 1)[:-1], np.linspace(0, 1, n_bins + 1)[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(ok[m].mean() - conf[m].mean())
    return float(e)


def subject_ci(y, pred, subj, n=2000, seed=0):
    """95 % CIs for S/V recall and macro-F1 by resampling subjects (per-subject confusion matrices)."""
    us = np.unique(subj)
    cms = np.stack([metrics.confusion(y[subj == s], pred[subj == s]) for s in us])
    rng = np.random.default_rng(seed)
    vals = {"S_se": [], "S_ppv": [], "V_se": [], "macro_f1_NSV": []}
    for _ in range(n):
        m = cms[rng.integers(0, len(us), len(us))].sum(0)
        tp, sup, prd = np.diag(m).astype(float), m.sum(1), m.sum(0)
        se = np.divide(tp, sup, out=np.full(5, np.nan), where=sup > 0)
        pp = np.divide(tp, prd, out=np.full(5, np.nan), where=prd > 0)
        f1 = np.where((se + pp) > 0, 2 * se * pp / (se + pp), 0.0)
        vals["S_se"].append(se[1]); vals["S_ppv"].append(pp[1]); vals["V_se"].append(se[2])
        vals["macro_f1_NSV"].append(np.nanmean(f1[:3]))
    return {k: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k, v in vals.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench", choices=["edb", "ltafdb", "smoke"])
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    if a.bench == "smoke":
        root, recs = Path("data/mitdb"), ["201", "208"]
    else:
        root = Path("data") / a.bench
        recs = sorted(json.loads(Path("benchmarks/r3_manifest.json").read_text())[a.bench]["header"])  # reserved list
    from scripts.experiments_r2 import load_pool  # baseline fit on exactly the development patients
    _, Xd, yd, _, _ = load_pool()
    b2r = M.fit_lr(Xd[:, M.FEATURE_SETS["rr_morph"]], yd)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(b2r,)) as ex:
        res = list(ex.map(_one, [(root, r, a.bench) for r in recs]))
    y = np.concatenate([r["y"] for r in res])
    subj = np.concatenate([np.full(len(r["y"]), r["subject"]) for r in res])
    recarr = np.concatenate([np.full(len(r["y"]), r["rec"]) for r in res])
    rhythm = np.concatenate([r["rhythm"] for r in res])
    names = list(res[0]["pred"])
    pred = {n: np.concatenate([r["pred"][n] for r in res]).astype(int) for n in names}
    prob = {n: np.concatenate([r["prob"][n] for r in res]) for n in names}
    pred["B0_all_normal"] = np.zeros_like(y)
    out = {"benchmark": a.bench, "records": len(recs), "subjects": int(len(np.unique(subj))),
           "class_counts": np.bincount(y, minlength=5).tolist(), "leads_used": dict(Counter(r["lead"] for r in res)),
           "excluded_annotation_symbols": dict(sum((Counter(r["other"]) for r in res), Counter())),
           "seconds": round(time.time() - t0), "models": {}}
    abn, af = np.isin(y, [1, 2, 3]), np.isin(rhythm, AF)
    tau = Predictor.load("models").tau
    for n in names + ["B0_all_normal"]:
        pr = pred[n]
        r = metrics.per_class(y, pr)
        row = {c: {k: r[c][k] for k in ("se", "ppv", "f1", "support")} for c in data.CLASSES}
        row.update({"macro_f1_NSV": r["macro_f1_NSV"], "accuracy": r["accuracy"], "confusion": r["confusion"],
                    "ci95_subjects": subject_ci(y, pr, subj)})
        if n in prob:
            p = prob[n]
            oh = np.eye(5)[y]
            row.update({"decision_ece": decision_ece(p, pr, y), "top_label_ece": metrics.ece(p, y),
                        "brier": float(((p - oh) ** 2).sum(1).mean()),
                        "logloss": float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean())})
            m_tau = tau if n == "round3" else Predictor.load(MODELS[n]).tau if n in MODELS else 0.5
            flag = (pr != 0) | (p[np.arange(len(y)), pr] < m_tau)
            row["triage"] = {"tau": m_tau, "capture_SVF": float(flag[abn].mean()), "capture_S": float(flag[y == 1].mean()),
                             "capture_V": float(flag[y == 2].mean()), "review_fraction": float(flag.mean())}
        if af.any():
            row["af_S_false_rate"] = float((pr[af & (y != 1)] == 1).mean())
            r2 = metrics.per_class(y[~af], pr[~af])
            row["outside_AF"] = {"S_se": r2["S"]["se"], "S_ppv": r2["S"]["ppv"], "V_se": r2["V"]["se"],
                                 "macro_f1_NSV": r2["macro_f1_NSV"]}
        sub = {}
        for s in np.unique(subj):
            m = subj == s
            sub[str(s)] = {"n": int(m.sum()), "S": [int((y[m] == 1).sum()), int(((y == 1) & (pr == 1) & m).sum())],
                           "V": [int((y[m] == 2).sum()), int(((y == 2) & (pr == 2) & m).sum())]}
        row["per_subject"] = sub
        out["models"][n] = row
        print(f"{n:15s} S {r['S']['se']:.3f}/{r['S']['ppv']:.3f}  V {r['V']['se']:.3f}/{r['V']['ppv']:.3f}  "
              f"F {r['F']['se']:.3f}  mF1 {r['macro_f1_NSV']:.3f}  " +
              (f"capture {row['triage']['capture_SVF']:.3f} review {row['triage']['review_fraction']:.3f}  "
               f"dECE {row['decision_ece']:.3f}" if "triage" in row else ""), flush=True)
    p3 = prob["round3"]
    out["triage_curve_round3"] = []
    for t in np.round(np.arange(0.3, 1.0, 0.05), 2):
        flag = (pred["round3"] != 0) | (p3[np.arange(len(y)), pred["round3"]] < t)
        out["triage_curve_round3"].append({"tau": float(t), "capture_SVF": float(flag[abn].mean()),
                                           "review_fraction": float(flag.mean())})
    e = np.array([r["det"] for r in res])
    out["detector"] = {"se": float(e[:, 2].sum() / e[:, 0].sum()), "ppv": float(e[:, 2].sum() / max(1, e[:, 1].sum()))}
    ey, ep = np.concatenate([r["e2e_y"] for r in res]), np.concatenate([r["e2e_pred"] for r in res]).astype(int)
    r = metrics.per_class(ey, ep)
    out["end_to_end_round3"] = {"S_se": r["S"]["se"], "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"], "V_ppv": r["V"]["ppv"],
                                "macro_f1_NSV": r["macro_f1_NSV"]}
    out["af_beats"] = int(af.sum())
    fp = (pred["round3"] == 1) & (y != 1)
    out["S_false_alarms_top_records"] = Counter(recarr[fp].tolist()).most_common(6)
    print({k: out[k] for k in ("class_counts", "leads_used", "detector", "end_to_end_round3", "af_beats", "seconds")})
    if a.bench == "smoke":
        return
    fig, ax = plt.subplots(figsize=(4.2, 4))
    ax.plot([0, 1], [0, 1], "k--", lw=1)
    for n in ("round3", "round2"):
        conf, ok = prob[n][np.arange(len(y)), pred[n]], pred[n] == y
        bins = np.linspace(0, 1, 11)
        xs, ys = [], []
        for lo, hi in zip(bins[:-1], bins[1:]):
            m = (conf > lo) & (conf <= hi)
            if m.any():
                xs.append(conf[m].mean()); ys.append(ok[m].mean())
        ax.plot(xs, ys, "o-", label=n)
    ax.set_xlabel("shown confidence of decided class"); ax.set_ylabel("accuracy"); ax.legend(fontsize=8)
    ax.set_title(f"Reliability on {a.bench}", fontsize=9)
    fig.tight_layout(); Path("results/figures").mkdir(parents=True, exist_ok=True)
    fig.savefig(f"results/figures/r3_{a.bench}_reliability.png", dpi=130); plt.close(fig)
    Path(f"results/final_r3_{a.bench}.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
