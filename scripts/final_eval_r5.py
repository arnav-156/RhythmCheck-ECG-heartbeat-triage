"""Round-5 final evaluation on the locked benchmark L5 (ROUND5_PROTOCOL.md). Run ONCE, after the round-5
decision is committed and the label-free validity gate (benchmarks/r5_timebase_check.json) has passed.

L5-B  MGH/MF (data/cache/l5/mghdb): beat-level, as final_eval_r4 (reference beats, all models; e2e for the
      deployed model). S is reported only if the manifest marks it eligible.
L5-AF SHDB-AF (data/cache/l5/shdb): rhythm-level only. AF false-S = share of AF-interval beats called S,
      V-call rate in AF (descriptive; V in AF is not labelled), p_af AUC (AF vs non-AF beats),
      record-level AF detection, detector Se/+P vs the published R peaks; e2e AF false-S.

Models: deployed (models/), round 3 (models/round3 if a round-5 model replaced it), round 2, B2r, B0.
Usage: python -m scripts.final_eval_r5 [l5|smoke] [--workers 2]
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts import final_eval_r4 as R4F
from scripts.final_eval_r3 import decision_ece, subject_ci

CACHE = Path("data/cache/l5")
MODELS = {"deployed": "models", "round3": "models/round3", "round2": "models/round2"}
TARGETS = {"S_se": 0.759, "V_se": 0.777, "capture_SVF": 0.90, "af_false_S_max": 0.20, "decision_ece_max": 0.05}
_G = {}


def _init(b2r):
    _G["models"] = {k: Predictor.load(d) for k, d in MODELS.items() if Path(d, "predictor.json").exists()}
    _G["b2r"] = b2r


def _one(path):
    z = np.load(path)
    fs = int(z["fs"])
    sig = dsp.preprocess(np.nan_to_num(z["sig"].astype(np.float32)), fs)
    s360 = np.clip((z["samples"] * data.FS / fs).round().astype(int), 0, len(sig) - 1)
    s360 = np.unique(s360)  # duplicate reference times would break windowing
    keep = np.searchsorted(np.clip((z["samples"] * data.FS / fs).round().astype(int), 0, len(sig) - 1), s360)
    w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
    out = {"record": str(z["record"]), "subject": str(z["subject"]), "y": z["y"].astype(int)[keep],
           "af": z["af"].astype(bool)[keep], "pred": {}, "prob": {}}
    for name, m in _G["models"].items():
        pred, p = m.predict(w, f)
        out["pred"][name], out["prob"][name] = pred.astype(np.int8), p.astype(np.float16)
    dep = _G["models"]["deployed"]
    out["p_af"] = dep.af.predict(features.af_inputs(f[:, 0])).astype(np.float16) if len(f) else np.zeros(0, np.float16)
    X = _G["models"]["round2"].inputs(f)
    pb = M.proba(_G["b2r"], X[:, M.FEATURE_SETS["rr_morph"]])
    out["pred"]["B2r"], out["prob"]["B2r"] = pb.argmax(1).astype(np.int8), pb.astype(np.float16)
    det = dsp.detect_beats(sig)
    ri, di = metrics.match_peaks(s360, det, int(0.15 * data.FS)) if len(det) else (np.zeros(0, int), np.zeros(0, int))
    out["det"] = (len(s360), len(det), len(ri))
    e2e = np.full(len(s360), -1, np.int8)
    extra = np.zeros(5, int)
    if len(det):
        pr2 = dep.predict(*features.extract(sig, det))[0]
        e2e[ri] = pr2[di]
        um = np.ones(len(det), bool); um[di] = False
        extra = np.bincount(pr2[um], minlength=5)
    out["e2e"], out["e2e_extra"] = e2e, extra
    return out


def auc(score, lab):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(lab, score)) if 0 < lab.mean() < 1 else None


def beat_level(res, s_eligible):
    cat = lambda k: np.concatenate([r[k] for r in res])
    y, af = cat("y"), cat("af")
    subj = np.concatenate([np.full(len(r["y"]), r["subject"]) for r in res])
    names = list(res[0]["pred"])
    pred = {n: np.concatenate([r["pred"][n] for r in res]).astype(int) for n in names}
    prob = {n: np.concatenate([r["prob"][n] for r in res]).astype(np.float32) for n in names}
    pred["B0_all_normal"] = np.zeros_like(y)
    out = {"records": len(res), "subjects": int(len(np.unique(subj))), "class_counts": np.bincount(y, minlength=5).tolist(),
           "S_eligible": s_eligible, "models": {}}
    abn = np.isin(y, [1, 2, 3])
    for n in names + ["B0_all_normal"]:
        pr = pred[n]
        row = {"all": R4F.nsv(y, pr), "ci95_subjects": subject_ci(y, pr, subj)}
        if n in prob:
            p = prob[n]
            row.update({"decision_ece": decision_ece(p, pr, y), "top_label_ece": metrics.ece(p, y)})
            tau = Predictor.load(MODELS[n]).tau if n in MODELS else 0.5
            flag = (pr != 0) | (p[np.arange(len(y)), pr] < tau)
            row["triage"] = {"tau": tau, "capture_SVF": float(flag[abn].mean()), "capture_V": float(flag[y == 2].mean()),
                             "capture_S": float(flag[y == 1].mean()) if (y == 1).any() else None,
                             "review_fraction": float(flag.mean())}
        vs = [(pr[(subj == s) & (y == 2)] == 2).mean() for s in np.unique(subj) if ((subj == s) & (y == 2)).sum() >= 10]
        row["subjects_V_lt_0.5"] = [int(np.sum(np.array(vs) < 0.5)), len(vs)]
        out["models"][n] = row
        a = row["all"]
        print(f"{n:14s} S {a['S_se']:.3f}/{a['S_ppv']:.3f}  V {a['V_se']:.3f}/{a['V_ppv']:.3f}  "
              + (f"capture {row['triage']['capture_SVF']:.3f} review {row['triage']['review_fraction']:.3f} "
                 f"dECE {row['decision_ece']:.3f}" if "triage" in row else ""), flush=True)
    e = np.array([r["det"] for r in res])
    out["detector"] = {"se": float(e[:, 2].sum() / e[:, 0].sum()), "ppv": float(e[:, 2].sum() / max(1, e[:, 1].sum()))}
    e2e, extra = cat("e2e"), np.sum([r["e2e_extra"] for r in res], 0)
    r = {}
    for c, nm in ((1, "S"), (2, "V")):
        tp = int(((e2e == c) & (y == c)).sum())
        r[f"{nm}_se"] = tp / max(1, int((y == c).sum()))
        r[f"{nm}_ppv"] = tp / max(1, int((e2e == c).sum()) + int(extra[c]))
    r["matched_fraction"], r["extra_called"] = float((e2e >= 0).mean()), extra.tolist()
    out["end_to_end_deployed"] = r
    return out


def rhythm_level(res):
    cat = lambda k: np.concatenate([r[k] for r in res])
    af = cat("af")
    out = {"records": len(res), "subjects": len({r["subject"] for r in res}), "beats": int(len(af)), "af_beats": int(af.sum()),
           "models": {}}
    for n in list(res[0]["pred"]):
        pr = np.concatenate([r["pred"][n] for r in res]).astype(int)
        per_rec = [float((r["pred"][n][r["af"]] == 1).mean()) for r in res if r["af"].sum() >= 100]
        out["models"][n] = {"af_false_S": float((pr[af] == 1).mean()), "af_V_call_rate": float((pr[af] == 2).mean()),
                            "nonaf_S_call_rate": float((pr[~af] == 1).mean()),
                            "af_false_S_record_median": float(np.median(per_rec)) if per_rec else None}
        print(f"{n:14s} AF false-S {out['models'][n]['af_false_S']:.3f}  V-call in AF {out['models'][n]['af_V_call_rate']:.3f}", flush=True)
    paf = np.concatenate([r["p_af"] for r in res]).astype(np.float32)
    out["p_af_beat_auc"] = auc(paf, af)
    rec_af = np.array([r["af"].any() for r in res])
    rec_call = np.array([(r["p_af"].astype(np.float32) > 0.7).mean() > 0.5 for r in res])
    out["record_af_detection"] = {"records_with_af": int(rec_af.sum()), "se": float(rec_call[rec_af].mean()) if rec_af.any() else None,
                                  "sp": float((~rec_call[~rec_af]).mean()) if (~rec_af).any() else None}
    e = np.array([r["det"] for r in res])
    out["detector"] = {"se": float(e[:, 2].sum() / e[:, 0].sum()), "ppv": float(e[:, 2].sum() / max(1, e[:, 1].sum()))}
    e2e = cat("e2e")
    m = af & (e2e >= 0)
    out["end_to_end_deployed"] = {"af_false_S": float((e2e[m] == 1).mean()) if m.any() else None}
    return out


def smoke_cache():
    d = Path("data/cache/l5_smoke"); d.mkdir(parents=True, exist_ok=True)
    for rec in ("201", "208"):
        raw, fs, _, samples, y, rhythm = data.load_annotated(Path("data/mitdb") / rec)
        np.savez(d / f"{rec}.npz", sig=raw, fs=fs, samples=samples, y=y, af=np.isin(rhythm, ["AFIB", "AFL"]), subject=rec, record=rec)
    return sorted(d.glob("*.npz"))


def run(files, workers, b2r):
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(b2r,)) as ex:
        return list(ex.map(_one, files))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench", nargs="?", default="l5", choices=["l5", "smoke"])
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    from scripts.experiments_r2 import load_pool
    _, Xd, yd, _, _ = load_pool()
    b2r = M.fit_lr(Xd[:, M.FEATURE_SETS["rr_morph"]], yd)
    t0 = time.time()
    if a.bench == "smoke":  # code-path test on DEVELOPMENT records only (mitdb 201, 208)
        files = smoke_cache()
        res = run(files, a.workers, b2r)
        print(json.dumps({"beat": beat_level(res, True)["end_to_end_deployed"], "rhythm": rhythm_level(res)["p_af_beat_auc"]}, default=float))
        return
    man = json.loads(Path("benchmarks/r5_manifest.json").read_text())
    gate = json.loads(Path("benchmarks/r5_timebase_check.json").read_text())
    out = {"protocol": "project_memory/ROUND5_PROTOCOL.md", "validity_gate": gate}
    if gate["mghdb"]["valid"]:
        res = run(sorted((CACHE / "mghdb").glob("*.npz")), a.workers, b2r)
        out["L5B_mghdb"] = beat_level(res, bool(man["mghdb"]["eligibility"]["S"]))
        del res
    if gate["shdb"]["valid"]:
        res = run(sorted((CACHE / "shdb").glob("*.npz")), a.workers, b2r)
        out["L5AF_shdb"] = rhythm_level(res)
        del res
    t = {}
    if "L5B_mghdb" in out:
        pm = out["L5B_mghdb"]["models"]["deployed"]
        if out["L5B_mghdb"]["S_eligible"]:
            t["S_se"] = pm["all"]["S_se"] >= TARGETS["S_se"]
        t.update({"V_se": pm["all"]["V_se"] >= TARGETS["V_se"], "capture_SVF": pm["triage"]["capture_SVF"] >= TARGETS["capture_SVF"],
                  "decision_ece": pm["decision_ece"] <= TARGETS["decision_ece_max"]})
    if "L5AF_shdb" in out:
        t["af_false_S"] = out["L5AF_shdb"]["models"]["deployed"]["af_false_S"] <= TARGETS["af_false_S_max"]
    out["targets"], out["seconds"] = t, round(time.time() - t0)
    print(t, out["seconds"])
    Path("results/final_r5_l5.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
