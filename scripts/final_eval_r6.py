"""Round-6 final evaluation on the locked benchmark L6 (project_memory/ROUND6_PROTOCOL.md). Run ONCE per valid
component, after the round-6 pick is committed and the label-free validity gate (benchmarks/r6_validity.json)
has passed. Every record's outputs are saved to results/r6/final_l6_records/<db>/ BEFORE any metric is
computed, so the predeclared analysis can be recomputed from disk without re-running the benchmark.

Usage: python -m scripts.final_eval_r6 [icentia cpsc | smoke] [--workers 2]
  smoke: code-path test on DEVELOPMENT records (mitdb 201, 208) only; writes under results/r6/smoke/.
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts.benchmark_r5 import lead_index
from scripts.benchmark_r6 import CACHE, DBS
from scripts.final_eval_r3 import decision_ece

OUT = Path("results/r6")
MODELS = {"deployed": "models", "round5_S2": "models/round5", "round3": "models/round3", "round2": "models/round2"}
TARGETS = {"S_se_nonAF": 0.759, "V_se": 0.777, "capture_SVF": 0.90, "decision_ece_max": 0.05, "af_false_S_max": 0.20}
NB, SEED = 2000, 0
_G = {}


def _init(b2r):
    _G["models"] = {k: Predictor.load(d) for k, d in MODELS.items() if Path(d, "predictor.json").exists()}
    _G["b2r"] = b2r


def _one(job):
    ann_path, sig_root, out_dir = job
    import wfdb
    z = np.load(ann_path, allow_pickle=False)
    rec = str(z["record"])
    dst = Path(out_dir) / (rec.replace("/", "__") + ".npz")
    if dst.exists():  # resume after a crash: predictions are deterministic and no metric has been computed yet
        return rec
    r = wfdb.rdrecord(str(Path(sig_root) / rec))
    fs = float(r.fs)
    raw = r.p_signal[:, lead_index(r.sig_name)].astype(np.float64)
    hours = len(raw) / fs / 3600
    sig = dsp.preprocess(np.nan_to_num(raw), fs)
    s_all = np.clip((z["samples"] * data.FS / fs).round().astype(int), 0, len(sig) - 1)
    s360, keep = np.unique(s_all, return_index=True)  # duplicate reference times would break windowing
    y, af = z["y"].astype(int)[keep], z["af"].astype(bool)[keep]
    w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
    o = {"record": rec, "subject": str(z["subject"]), "y": y.astype(np.int8), "af": af, "hours": hours}
    for name, m in _G["models"].items():
        pr, p = m.predict(w, f)
        o[f"pred_{name}"], o[f"prob_{name}"] = pr.astype(np.int8), p.astype(np.float16)
        o[f"tau_{name}"] = m.tau
    dep = _G["models"]["deployed"]
    o["p_af"] = dep.af.predict(features.af_inputs(f[:, 0])).astype(np.float16) if len(f) else np.zeros(0, np.float16)
    pb = M.proba(_G["b2r"], _G["models"]["round2"].inputs(f)[:, M.FEATURE_SETS["rr_morph"]])
    o["pred_B2r"], o["prob_B2r"] = pb.argmax(1).astype(np.int8), pb.astype(np.float16)
    det = dsp.detect_beats(sig)
    ri, di = metrics.match_peaks(s360, det, int(0.15 * data.FS)) if len(det) else (np.zeros(0, int), np.zeros(0, int))
    ri, di = np.asarray(ri, int), np.asarray(di, int)
    e2e, extra = np.full(len(s360), -1, np.int8), np.zeros(5, int)
    if len(det):
        pr2 = dep.predict(*features.extract(sig, det))[0]
        e2e[ri] = pr2[di]
        um = np.ones(len(det), bool); um[di] = False
        extra = np.bincount(pr2[um], minlength=5)
    o.update({"e2e": e2e, "e2e_extra": extra, "n_ref": len(s360), "n_det": len(det), "n_match": len(ri)})
    tmp = dst.with_suffix(".part.npz")
    np.savez_compressed(tmp, **o)
    tmp.replace(dst)  # atomic: a crash never leaves a truncated record file that resume would trust
    return rec


# ---------------- analysis (from saved per-record files only) ----------------
def load_records(out_dir):
    res = []
    for p in sorted(Path(out_dir).glob("*.npz")):
        if p.name.endswith(".part.npz"):
            continue
        z = np.load(p)
        res.append({k: (z[k].item() if z[k].ndim == 0 else z[k]) for k in z.files})
    return res


def _counts(y, pr):
    """Per-class [tp, support, called] for N, S, V, F (called among labelled N/S/V/F beats)."""
    return np.array([[((y == c) & (pr == c)).sum(), (y == c).sum(), (pr == c).sum()] for c in range(4)], float)


def _rates(c):
    se = np.divide(c[:, 0], c[:, 1], out=np.full(4, np.nan), where=c[:, 1] > 0)
    pp = np.divide(c[:, 0], c[:, 2], out=np.full(4, np.nan), where=c[:, 2] > 0)
    f1 = np.where(np.nan_to_num(se + pp) > 0, 2 * se * pp / (se + pp), 0.0)
    return {"N_se": se[0], "S_se": se[1], "V_se": se[2], "F_se": se[3], "N_ppv": pp[0], "S_ppv": pp[1], "V_ppv": pp[2],
            "F_ppv": pp[3], "S_f1": f1[1], "V_f1": f1[2], "macro_f1_NSV": float(np.nanmean(f1[:3]))}


def boot(units, stat, n=NB, seed=SEED):
    """Subject bootstrap: units = per-subject arrays (summed), stat(sum) -> dict of floats. Same resamples for
    every call with the same seed and subject count, so differences of two calls are paired."""
    U = np.stack(units)
    rng = np.random.default_rng(seed)
    vals = {}
    for _ in range(n):
        s = stat(U[rng.integers(0, len(U), len(U))].sum(0))
        for k, v in s.items():
            vals.setdefault(k, []).append(v)
    return {k: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k, v in vals.items()}


def model_names(res):
    return [k[5:] for k in res[0] if k.startswith("pred_")]


def beat_level(res):
    """L6-B: reference-beat metrics, calibration, triage, AF split, per-subject, e2e; subject-bootstrap CIs."""
    ev = [np.isin(r["y"], [0, 1, 2, 3]) for r in res]
    subj = np.array([r["subject"] for r in res])
    us = np.unique(subj)
    names = model_names(res) + ["B0_all_normal"]
    pred = lambda r, n: np.zeros_like(r["y"], int) if n == "B0_all_normal" else r[f"pred_{n}"].astype(int)
    out = {"records": len(res), "subjects": int(len(us)), "class_counts": np.bincount(np.concatenate([r["y"] for r in res]), minlength=5).tolist(),
           "models": {}}
    per_subj = {}
    for n in names:
        cs = {s: np.zeros((3, 4, 3)) for s in us}  # all / outside AF / inside AF
        for r, e in zip(res, ev):
            y, pr, af = r["y"].astype(int), pred(r, n), r["af"]
            for j, m in enumerate((e, e & ~af, e & af)):
                cs[r["subject"]][j] += _counts(y[m], pr[m])
        per_subj[n] = np.stack([cs[s] for s in us])
        tot = per_subj[n].sum(0)
        row = {"all": _rates(tot[0]), "outside_AF": _rates(tot[1]), "inside_AF": _rates(tot[2]),
               "confusion": metrics.confusion(np.concatenate([r["y"][e] for r, e in zip(res, ev)]).astype(int),
                                              np.concatenate([pred(r, n)[e] for r, e in zip(res, ev)])).tolist()}
        row["ci95_subjects"] = boot(list(per_subj[n][:, 0]), lambda c: {k: v for k, v in _rates(c).items() if k in ("S_se", "S_ppv", "V_se", "V_ppv", "macro_f1_NSV")})
        row["ci95_subjects_outside_AF"] = boot(list(per_subj[n][:, 1]), lambda c: {"S_se": _rates(c)["S_se"]})
        y = np.concatenate([r["y"][e] for r, e in zip(res, ev)]).astype(int)
        pr = np.concatenate([pred(r, n)[e] for r, e in zip(res, ev)])
        if n != "B0_all_normal":
            p = np.concatenate([r[f"prob_{n}"][e] for r, e in zip(res, ev)]).astype(np.float32)
            p = p / p.sum(1, keepdims=True)
            onehot = np.eye(p.shape[1])[y]
            row.update({"decision_ece": decision_ece(p, pr, y), "top_label_ece": metrics.ece(p, y),
                        "brier": float(((p - onehot) ** 2).sum(1).mean()),
                        "logloss": float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-7, 1)).mean())})
            tau = float(res[0].get(f"tau_{n}", 0.5))
            flag = (pr != 0) | (p[np.arange(len(y)), pr] < tau)
            abn = np.isin(y, [1, 2, 3])
            row["triage"] = {"tau": tau, "capture_SVF": float(flag[abn].mean()), "capture_S": float(flag[y == 1].mean()) if (y == 1).any() else None,
                             "capture_V": float(flag[y == 2].mean()) if (y == 2).any() else None, "review_fraction": float(flag.mean())}
        for c, nm in ((1, "S"), (2, "V")):
            rs = [(pred(r, n)[r["y"] == c] == c).mean() for r in res if (r["y"] == c).sum() >= 10]
            row[f"records_{nm}_recall_dist"] = {"n": len(rs), "lt_0.5": int(np.sum(np.array(rs) < 0.5)),
                                                "q25_50_75": np.percentile(rs, [25, 50, 75]).tolist() if rs else None}
        out["models"][n] = row
        a = row["all"]
        print(f"{n:15s} S {a['S_se']:.3f}/{a['S_ppv']:.3f}  V {a['V_se']:.3f}/{a['V_ppv']:.3f}  F1 {a['macro_f1_NSV']:.3f}", flush=True)
    # paired differences on the same subject resamples
    pairs = [("deployed", "round5_S2"), ("deployed", "round3"), ("round5_S2", "round3")]
    out["paired_diff_ci95"] = {}
    for a_, b_ in pairs:
        if a_ in per_subj and b_ in per_subj:
            st = lambda c: {k: _rates(c[0])[k] - _rates(c[1])[k] for k in ("S_se", "S_ppv", "V_se", "V_ppv", "macro_f1_NSV")}
            U = [np.stack([x, z]) for x, z in zip(per_subj[a_][:, 0], per_subj[b_][:, 0])]
            pt = st(np.stack([per_subj[a_][:, 0].sum(0), per_subj[b_][:, 0].sum(0)]))
            out["paired_diff_ci95"][f"{a_}-{b_}"] = {"point": pt, "ci95": boot(U, st)}
    out["end_to_end_deployed"] = e2e(res, ev)
    out["af"] = af_metrics(res)
    return out


def e2e(res, ev):
    tot = {"n_ref": 0, "n_det": 0, "n_match": 0}
    c = np.zeros((2, 3))
    false_v = hours = 0.0
    for r, e in zip(res, ev):
        for k in tot:
            tot[k] += int(r[k])
        y, p, ex = r["y"].astype(int), r["e2e"].astype(int), r["e2e_extra"]
        for j, cl in enumerate((1, 2)):
            c[j] += [((y == cl) & (p == cl) & e).sum(), ((y == cl) & e).sum(), ((p == cl) & e).sum() + ex[cl]]
        false_v += ((p == 2) & (y != 2)).sum() + ex[2]
        hours += float(r["hours"])
    return {"detector_se": tot["n_match"] / max(1, tot["n_ref"]), "detector_ppv": tot["n_match"] / max(1, tot["n_det"]),
            "missed_rate": 1 - tot["n_match"] / max(1, tot["n_ref"]), "extra_rate": 1 - tot["n_match"] / max(1, tot["n_det"]),
            "S_se": c[0, 0] / max(1, c[0, 1]), "S_ppv": c[0, 0] / max(1, c[0, 2]),
            "V_se": c[1, 0] / max(1, c[1, 1]), "V_ppv": c[1, 0] / max(1, c[1, 2]),
            "false_V_per_hour": false_v / max(hours, 1e-9), "hours": hours}


def af_metrics(res):
    """AF false-S on N-labelled beats inside AF; by burden tertile; transition vs interior; p_af AUC; e2e."""
    from sklearn.metrics import roc_auc_score
    out = {"af_N_beats": int(sum(((r["y"] == 0) & r["af"]).sum() for r in res)),
           "af_subjects_ge100": len({r["subject"] for r in res if ((r["y"] == 0) & r["af"]).sum() >= 100}), "models": {}}
    burden = {r["record"]: float(r["af"].mean()) for r in res if r["af"].any()}
    cuts = np.percentile(list(burden.values()), [100 / 3, 200 / 3]) if burden else [0, 0]

    def trans(af):
        ch = np.flatnonzero(np.diff(af.astype(int)) != 0)
        d = np.full(len(af), 10**9)
        for c in ch:
            d = np.minimum(d, np.abs(np.arange(len(af)) - c))
        return d <= 10
    tr = {r["record"]: trans(r["af"]) for r in res}
    subj = np.array([r["subject"] for r in res]); us = np.unique(subj)
    for n in model_names(res):
        m_all = []
        row = {}
        num = den = 0
        terc = np.zeros((3, 2)); tv = np.zeros((2, 2)); vcall = nonaf = nonaf_d = 0
        per_rec, per_s = [], {s: np.zeros(2) for s in us}
        for r in res:
            nb = (r["y"] == 0)
            pr = r[f"pred_{n}"].astype(int)
            m = nb & r["af"]
            k, d = int((pr[m] == 1).sum()), int(m.sum())
            num += k; den += d
            per_s[r["subject"]] += [k, d]
            vcall += int((pr[r["af"]] == 2).sum())
            nonaf += int((pr[~r["af"] & np.isin(r["y"], [0, 1, 2, 3])] == 1).sum()); nonaf_d += int((~r["af"] & np.isin(r["y"], [0, 1, 2, 3])).sum())
            if d >= 100:
                per_rec.append(k / d)
            if d:
                t = int(np.searchsorted(cuts, burden[r["record"]], "right"))
                terc[min(t, 2)] += [k, d]
                for j, sel in enumerate((tr[r["record"]], ~tr[r["record"]])):
                    tv[j] += [int((pr[m & sel] == 1).sum()), int((m & sel).sum())]
        row = {"af_false_S": num / max(1, den), "af_false_S_record_median": float(np.median(per_rec)) if per_rec else None,
               "af_V_call_rate": vcall / max(1, sum(int(r["af"].sum()) for r in res)), "nonaf_S_call_rate": nonaf / max(1, nonaf_d),
               "af_false_S_by_burden_tertile": [t[0] / t[1] if t[1] else None for t in terc],
               "af_false_S_transition_vs_interior": [t[0] / t[1] if t[1] else None for t in tv]}
        if den:
            row["ci95_subjects"] = boot([per_s[s] for s in us], lambda c: {"af_false_S": c[0] / c[1] if c[1] else np.nan})
        out["models"][n] = row
        print(f"{n:15s} AF false-S {row['af_false_S']:.3f}", flush=True)
    af = np.concatenate([r["af"] for r in res]); paf = np.concatenate([r["p_af"] for r in res]).astype(np.float32)
    out["p_af_beat_auc"] = float(roc_auc_score(af, paf)) if 0 < af.mean() < 1 else None
    m = np.concatenate([(r["y"] == 0) & r["af"] & (r["e2e"] >= 0) for r in res])
    e = np.concatenate([r["e2e"] for r in res]).astype(int)
    out["e2e_deployed_af_false_S"] = float((e[m] == 1).mean()) if m.any() else None
    return out


# ---------------- driver ----------------
def b2r_model():
    from scripts.experiments_r2 import load_pool
    _, Xd, yd, _, _ = load_pool()
    return M.fit_lr(Xd[:, M.FEATURE_SETS["rr_morph"]], yd)


def run(jobs, workers):
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(b2r_model(),)) as ex:
        for i, rec in enumerate(ex.map(_one, jobs)):
            if i % 50 == 0:
                print("done", i + 1, rec, flush=True)


def smoke():
    from scripts.benchmark_r6 import AAMI
    ann, out = OUT / "smoke" / "ann", OUT / "smoke" / "records"
    ann.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)
    for rec in ("201", "208"):
        _, fs, _, samples, y, rhythm = data.load_annotated(Path("data/mitdb") / rec)
        np.savez(ann / f"{rec}.npz", samples=samples, y=y, af=np.isin(rhythm, ["AFIB", "AFL"]), subject=rec, record=rec, fs=fs)
    run([(str(p), "data/mitdb", str(out)) for p in sorted(ann.glob("*.npz"))], 2)
    r = beat_level(load_records(out))
    print(json.dumps({"e2e": r["end_to_end_deployed"], "af": r["af"]["models"]["deployed"]}, default=float, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dbs", nargs="+", choices=["icentia", "cpsc", "smoke"])
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.dbs == ["smoke"]:
        return smoke()
    gate = json.loads(Path("benchmarks/r6_validity.json").read_text())
    man = json.loads(Path("benchmarks/r6_manifest.json").read_text())
    res_path = OUT / "final_l6.json"
    allres = json.loads(res_path.read_text()) if res_path.exists() else {"protocol": "project_memory/ROUND6_PROTOCOL.md"}
    for db in a.dbs:
        assert gate[db]["valid"], f"{db} failed the validity gate: not run"
        assert db not in allres, f"{db} already consumed: a completed run is never repeated"
        out = OUT / "final_l6_records" / db
        out.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        run([(str(p), str(DBS[db][1]), str(out)) for p in sorted((CACHE / db).glob("*.npz"))], a.workers)
        r = beat_level(load_records(out))
        r["eligibility"], r["seconds"] = man[db]["eligibility"], round(time.time() - t0)
        dep, el = r["models"]["deployed"], man[db]["eligibility"]
        t = {}
        if db == "icentia":
            if el["S"]:
                t["S_se_nonAF"] = dep["outside_AF"]["S_se"] >= TARGETS["S_se_nonAF"]
            if el["V"]:
                t["V_se"] = dep["all"]["V_se"] >= TARGETS["V_se"]
            t["capture_SVF"] = dep["triage"]["capture_SVF"] >= TARGETS["capture_SVF"]
            t["decision_ece"] = dep["decision_ece"] <= TARGETS["decision_ece_max"]
        if el["AF"]:
            t["af_false_S"] = r["af"]["models"]["deployed"]["af_false_S"] <= TARGETS["af_false_S_max"]
        r["targets"] = t
        allres[db] = r
        res_path.write_text(json.dumps(allres, indent=1, default=float))
        print(db, t, r["seconds"], flush=True)


if __name__ == "__main__":
    main()
