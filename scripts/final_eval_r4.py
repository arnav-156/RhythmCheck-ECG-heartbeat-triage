"""Round-4 final evaluation on the locked benchmark L4 (VitalDB Arrhythmia, ROUND4_PROTOCOL.md + A-L4MAP).
Run ONCE, after the round-4 model is committed. Nothing is tuned here.

Input: data/cache/l4/<case>.npz from `python -m scripts.benchmark_r4 manifest` (lead II, 500 Hz, harmonised
labels y, published labels y_raw, af, badq, subject). One case = one upload (the app sees one recording).

Models compared on the same reference beats: round 4 (models/), round 3 (models/round3 if archived, else
models/ = round 3), round 2 (models/round2), B2r (linear, RR + morphology, fit on the 100 dev patients), B0.
End-to-end (app detector) for the round-4 model. CIs resample subjects.

Usage: python -m scripts.final_eval_r4 [l4|smoke] [--workers 4]
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts.final_eval_r3 import decision_ece, subject_ci

CACHE = Path("data/cache/l4")
MODELS = {"round4": "models", "round3": "models/round3", "round2": "models/round2"}
TARGETS = {"S_se_outside_AF": 0.759, "V_se": 0.777, "capture_SVF": 0.90, "af_false_S_max": 0.20, "decision_ece_max": 0.05}
_G = {}


def _init(b2r):
    _G["models"] = {k: Predictor.load(d) for k, d in MODELS.items() if Path(d, "predictor.json").exists()}
    _G["b2r"] = b2r


def _one(path):
    z = np.load(path)
    fs = int(z["fs"])
    sig = dsp.preprocess(z["sig"].astype(np.float32), fs)
    s360 = np.clip((z["samples"] * data.FS / fs).round().astype(int), 0, len(sig) - 1)
    w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
    out = {"case": int(z["case"]), "subject": int(z["subject"]), "y": z["y"].astype(int), "y_raw": z["y_raw"].astype(int),
           "af": z["af"].astype(bool), "badq": z["badq"].astype(bool), "pred": {}, "prob": {}}
    for name, m in _G["models"].items():
        pred, p = m.predict(w, f)
        out["pred"][name], out["prob"][name] = pred.astype(np.int8), p.astype(np.float32)
    X = _G["models"]["round2"].inputs(f)
    pb = M.proba(_G["b2r"], X[:, M.FEATURE_SETS["rr_morph"]])
    out["pred"]["B2r"], out["prob"]["B2r"] = pb.argmax(1).astype(np.int8), pb.astype(np.float32)
    det = dsp.detect_beats(sig)
    ri, di = metrics.match_peaks(s360, det, int(0.15 * data.FS)) if len(det) else (np.zeros(0, int), np.zeros(0, int))
    out["det"] = (len(s360), len(det), len(ri))
    e2e = np.full(len(s360), -1, np.int8)
    extra = np.zeros(5, int)
    if len(det):
        pr2 = _G["models"]["round4"].predict(*features.extract(sig, det))[0]
        e2e[ri] = pr2[di]
        um = np.ones(len(det), bool); um[di] = False
        extra = np.bincount(pr2[um], minlength=5)
    out["e2e"], out["e2e_extra"] = e2e, extra
    return out


def smoke_cache():
    d = Path("data/cache/l4_smoke"); d.mkdir(parents=True, exist_ok=True)
    for rec in ("201", "208"):
        raw, fs, _, samples, y, rhythm = data.load_annotated(Path("data/mitdb") / rec)
        np.savez(d / f"{rec}.npz", sig=raw, fs=fs, samples=samples, y=y, y_raw=y, af=np.isin(rhythm, ["AFIB", "AFL"]),
                 badq=np.zeros(len(y), bool), subject=int(rec), case=int(rec))
    return sorted(d.glob("*.npz"))


def nsv(y, pr):
    r = metrics.per_class(y, pr)
    return {"S_se": r["S"]["se"], "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"], "V_ppv": r["V"]["ppv"],
            "S_support": r["S"]["support"], "V_support": r["V"]["support"], "macro_f1_NSV": r["macro_f1_NSV"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench", nargs="?", default="l4", choices=["l4", "smoke"])
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.bench == "smoke":  # code-path test on DEVELOPMENT records (mitdb 201, 208) in L4 cache format
        files = smoke_cache()
    else:
        files = sorted(CACHE.glob("*.npz"), key=lambda p: int(p.stem))
    from scripts.experiments_r2 import load_pool
    _, Xd, yd, _, _ = load_pool()
    b2r = M.fit_lr(Xd[:, M.FEATURE_SETS["rr_morph"]], yd)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(b2r,)) as ex:
        res = list(ex.map(_one, files))
    cat = lambda k: np.concatenate([r[k] for r in res])
    y, y_raw, af, badq = cat("y"), cat("y_raw"), cat("af"), cat("badq")
    subj = np.concatenate([np.full(len(r["y"]), r["subject"]) for r in res])
    names = list(res[0]["pred"])
    pred = {n: np.concatenate([r["pred"][n] for r in res]).astype(int) for n in names}
    prob = {n: np.concatenate([r["prob"][n] for r in res]) for n in names}
    pred["B0_all_normal"] = np.zeros_like(y)
    out = {"benchmark": "L4 VitalDB Arrhythmia (A-L4MAP harmonised labels)", "cases": len(res),
           "subjects": int(len(np.unique(subj))), "class_counts": np.bincount(y, minlength=5).tolist(),
           "af_beats": int(af.sum()), "seconds": None, "models": {}}
    nonaf, abn = ~af, np.isin(y, [1, 2, 3])
    for n in names + ["B0_all_normal"]:
        pr = pred[n]
        row = {"all": nsv(y, pr), "outside_AF": nsv(y[nonaf], pr[nonaf]),
               "published_labels_secondary": nsv(y_raw, pr),
               "ci95_subjects_outside_AF": subject_ci(y[nonaf], pr[nonaf], subj[nonaf]),
               "af_false_S": float((pr[af & (y == 0)] == 1).mean()) if af.any() else None,
               "good_quality_only": nsv(y[~badq & nonaf], pr[~badq & nonaf])}
        if n in prob:
            p, oh = prob[n], np.eye(5)[y]
            row.update({"decision_ece": decision_ece(p, pr, y), "decision_ece_AF": decision_ece(p[af], pr[af], y[af]),
                        "top_label_ece": metrics.ece(p, y), "brier": float(((p - oh) ** 2).sum(1).mean()),
                        "logloss": float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1)).mean())})
            tau = Predictor.load(MODELS[n]).tau if n in MODELS else 0.5
            flag = (pr != 0) | (p[np.arange(len(y)), pr] < tau)
            row["triage"] = {"tau": tau, "capture_SVF": float(flag[abn].mean()), "capture_S": float(flag[y == 1].mean()),
                             "capture_V": float(flag[y == 2].mean()), "review_fraction": float(flag.mean()),
                             "review_fraction_AF": float(flag[af].mean()) if af.any() else None}
        vs = [(pr[(subj == s) & (y == 2)] == 2).mean() for s in np.unique(subj) if ((subj == s) & (y == 2)).sum() >= 10]
        row["subjects_V_lt_0.5"] = [int(np.sum(np.array(vs) < 0.5)), len(vs)]
        out["models"][n] = row
        o = row["outside_AF"]
        print(f"{n:14s} S(non-AF) {o['S_se']:.3f}/{o['S_ppv']:.3f}  V {row['all']['V_se']:.3f}/{row['all']['V_ppv']:.3f}  "
              f"AF false-S {row['af_false_S']}  " + (f"capture {row['triage']['capture_SVF']:.3f} review "
              f"{row['triage']['review_fraction']:.3f} dECE {row['decision_ece']:.3f}" if "triage" in row else ""), flush=True)
    e = np.array([r["det"] for r in res])
    out["detector"] = {"se": float(e[:, 2].sum() / e[:, 0].sum()), "ppv": float(e[:, 2].sum() / max(1, e[:, 1].sum()))}
    e2e, extra = cat("e2e"), np.sum([r["e2e_extra"] for r in res], 0)
    m = e2e >= 0
    r4 = {}
    for c, nm in ((1, "S"), (2, "V")):
        mask = nonaf if nm == "S" else np.ones(len(y), bool)
        tp = int(((e2e == c) & (y == c) & mask).sum())
        r4[f"{nm}_se"] = tp / max(1, int(((y == c) & mask).sum()))
        r4[f"{nm}_ppv"] = tp / max(1, int(((e2e == c) & mask).sum()) + int(extra[c]))
    r4["matched_fraction"], r4["extra_called"] = float(m.mean()), extra.tolist()
    out["end_to_end_round4"] = r4
    pm = out["models"]["round4"]
    out["targets"] = {"S_se_outside_AF": pm["outside_AF"]["S_se"] >= TARGETS["S_se_outside_AF"],
                      "V_se": pm["all"]["V_se"] >= TARGETS["V_se"],
                      "capture_SVF": pm["triage"]["capture_SVF"] >= TARGETS["capture_SVF"],
                      "af_false_S": pm["af_false_S"] <= TARGETS["af_false_S_max"],
                      "decision_ece": pm["decision_ece"] <= TARGETS["decision_ece_max"]}
    out["seconds"] = round(time.time() - t0)
    print({k: out[k] for k in ("class_counts", "af_beats", "detector", "end_to_end_round4", "targets", "seconds")})
    if a.bench == "l4":
        Path("results/final_r4_l4.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
