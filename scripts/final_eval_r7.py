"""Round-7 final evaluation on the locked benchmark L7 (project_memory/ROUND7_PROTOCOL.md). Run ONCE, after the pick is
committed. `run` stores the deployed app pipeline's output for every record (no label is used); `report` computes the
predeclared metrics from those files only.
Usage: python -m scripts.final_eval_r7 run [--workers 2] | report | smoke
"""
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, evalr7 as E, metrics
from rhythmcheck.data import CLASSES
from rhythmcheck.pipeline import Predictor, analyze
from scripts.benchmark_r7 import TOL, labels, records, signal

OUT, BLOCK = Path("results/r7/final_l7_records"), 2.5
STRATA = (("clean", 0, 0.025), ("moderate", 0.025, 0.05), ("heavy", 0.05, np.inf))


def predict(sig, fs, pred):
    a = analyze(sig, fs, pred)
    b = a.beats
    det = b["sample"].to_numpy(np.int64)
    return {"det": det, "cls": np.array([CLASSES.index(c) for c in b["class"]], np.int8), "conf": b["confidence"].to_numpy(np.float32),
            "review": b["needs_review"].to_numpy(bool), "p_af": b["p_af"].to_numpy(np.float32), "noise": dsp.noise_index(a.signal, det, BLOCK).astype(np.float32),
            "n_samples": len(a.signal), "hours": len(sig) / fs / 3600, "warnings": np.array(a.warnings)}


def _one(job):
    part, rec = job
    dst = OUT / part / f"{rec}.npz"
    if not dst.exists():  # resume after a crash: output is deterministic and no metric exists yet
        o = predict(*signal(part, rec), Predictor.load("models"))
        tmp = dst.with_suffix(".part")
        with open(tmp, "wb") as f:
            np.savez_compressed(f, **o)
        tmp.replace(dst)
    return part, rec


def run(workers):
    val, t0 = json.loads(Path("benchmarks/r7_validity.json").read_text()), time.time()
    jobs = [(p, r) for p, rs in records().items() if val[p]["pass"] for r in rs]
    for p in {j[0] for j in jobs}:
        (OUT / p).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(workers) as ex:
        for i, j in enumerate(ex.map(_one, jobs)):
            print(i + 1, "/", len(jobs), *j, round(time.time() - t0), "s", flush=True)


def boot(rows, num, den, **k):
    return E.cluster_bootstrap([num(r) for r in rows], [den(r) for r in rows], **k)


def beats_part(part, z, t, c):
    """One patient's rows for L7-V / L7-N. Labels: t seconds, c class."""
    det, isv, n = z["det"], z["cls"] == 2, int(z["n_samples"])
    ref = np.clip(np.round(t * data.FS).astype(int), 0, n - 1)
    ri, di = metrics.match_peaks(ref, det, TOL)
    lab = np.full(len(det), -1); lab[di] = c[ri]
    blk = lambda p: z["noise"][np.minimum(p // int(BLOCK * data.FS), len(z["noise"]) - 1)]
    nd, nr, nb = blk(det), blk(ref), z["noise"]
    nd[di] = nr[ri]  # A-N2: the reference beat's block decides, so a match never sits in two strata
    annotated, ann_b, hours = np.ones(len(det), bool), np.ones(len(nb), bool), float(z["hours"])
    if part == "L7-N":  # amendment A-N1
        edges = np.concatenate([[-np.inf], ref, [np.inf]])
        def inside(p):
            k = np.searchsorted(edges, p, "right")
            return edges[np.minimum(k, len(edges) - 1)] - edges[k - 1] <= 3 * data.FS
        annotated = inside(det) | (lab >= 0)
        ann_b = inside((np.arange(len(nb)) + 0.5) * BLOCK * data.FS)  # strata hours: labelled time only, as their counts
        g = np.diff(ref)
        hours = float(g[g <= 3 * data.FS].sum() / data.FS / 3600)
    row = lambda md, mr, h: {**E.v_summary(lab[md], isv[md], (mr & (c == 2)).sum(), h), "V_reviewed": int((md & (lab == 2) & z["review"]).sum()),
                             "S_ref": int((mr & (c == 1)).sum()), "S_called": int((md & (lab == 1) & (z["cls"] == 1)).sum()), "S_reviewed": int((md & (lab == 1) & z["review"]).sum()),
                             "reviewed": int((md & z["review"]).sum()), "events": int(md.sum())}
    out = {"all": row(annotated, np.ones(len(ref), bool), hours), "unannotated_events": int((~annotated).sum()), "unannotated_V_calls": int((isv & ~annotated).sum()),
           "unannotated_V_by_noise": {nm: int((isv & ~annotated & (nd > lo if lo else nd >= 0) & (nd <= hi)).sum()) for nm, lo, hi in STRATA},
           "recorded_hours": float(z["hours"]), "V_calls_all_hours_false": int((isv & (lab != 2)).sum()), "V_detected": int((lab == 2).sum())}
    for nm, lo, hi in STRATA:
        f = lambda v: (v > lo if lo else v >= 0) & (v <= hi)
        out[nm] = row(annotated & f(nd), f(nr), float((f(nb) & ann_b).sum() * BLOCK / 3600))
    out["unmeasured"] = row(annotated & np.isnan(nd), np.isnan(nr), float((np.isnan(nb) & ann_b).sum() * BLOCK / 3600))
    return out


def af_part(z, a, b):
    det, s = z["det"] / data.FS, z["cls"] == 1
    rh = np.zeros(len(det), int)
    for x, y in zip(a, b):
        rh[(det >= x - 0.15) & (det < y - 0.15)] = 1  # onset = first AF beat, end = first normal beat
    since, to, ln = E.af_distance(rh)
    near = np.minimum(since, to)
    M_ = {"AF_all": rh == 1, "AF_near10": (rh == 1) & (near < 10), "AF_onset10": (rh == 1) & (since < 10), "AF_end10": (rh == 1) & (to < 10),
          "AF_10-80": (rh == 1) & (near >= 10) & (near < 80), "AF_stable80": (rh == 1) & (near >= 80), "AF_episode<30": (rh == 1) & (ln < 30),
          "AF_episode30-1000": (rh == 1) & (ln >= 30) & (ln < 1000), "AF_episode>=1000": (rh == 1) & (ln >= 1000),
          "nonAF_near10": (rh == 0) & (near < 10), "nonAF_stable80": (rh == 0) & (near >= 80)}
    return {"episodes": len(a), "burden": float(rh.mean()), "hours": float(z["hours"]), "median_paf_AF": float(np.median(z["p_af"][rh == 1])) if rh.any() else None,
            "AF_hours_beats": int(rh.sum()), "V_in_AF": [int((rh & (z["cls"] == 2)).sum()), int(rh.sum())], **{k: [int((m & s).sum()), int(m.sum())] for k, m in M_.items()},
            "reviewed": [int(z["review"].sum()), len(det)]}


def summarise(part, rows):
    R, o = list(rows.values()), {}
    if part == "L7-AF":
        for k in [k for k, v in R[0].items() if isinstance(v, list)]:
            o[k] = {**boot(R, lambda r: r[k][0], lambda r: r[k][1]), "beats": sum(r[k][1] for r in R)}
        for nm, lo, hi in (("burden<10%", 0, 0.1), ("burden10-50%", 0.1, 0.5), ("burden>=50%", 0.5, 1.01)):
            q = [r for r in R if lo < r["burden"] <= hi or (lo == 0.5 and r["burden"] >= lo)]
            o["AF_all " + nm] = boot(q, lambda r: r["AF_all"][0], lambda r: r["AF_all"][1]) if q else E.NOT_MEASURABLE
        return o
    fl = lambda r: sum(r[b] for b in E.BUCKETS if b.startswith("false"))
    for st in ("all", "clean", "moderate", "heavy", "unmeasured"):
        q = [r[st] for r in R]
        o[st] = {"V_recall": boot(q, lambda r: r["true_V"], lambda r: r["ref_V"]), "V_precision": boot(q, lambda r: r["true_V"], lambda r: r["true_V"] + fl(r)),
                 "false_V_per_h": boot(q, fl, lambda r: r["hours"]), "V_capture": boot(q, lambda r: r["V_reviewed"], lambda r: r["ref_V"]),
                 "S_recall": boot(q, lambda r: r["S_called"], lambda r: r["S_ref"]), "S_capture": boot(q, lambda r: r["S_reviewed"], lambda r: r["S_ref"]),
                 "reviewed_share": boot(q, lambda r: r["reviewed"], lambda r: r["events"]), "missed_true_V": sum(r["ref_V"] - r["true_V"] for r in q),
                 "counts": {b: sum(r[b] for r in q) for b in (*E.BUCKETS, "ref_V", "S_ref", "hours", "events")},
                 "per_h": {b: E.cluster_bootstrap([r[b] for r in q], [r["hours"] for r in q]) for b in E.BUCKETS if b.startswith("false")}}
    o["false_V_per_recorded_h"] = boot(R, lambda r: r["V_calls_all_hours_false"], lambda r: r["recorded_hours"])
    if part == "L7-V":
        o["note"] = "false_on_extra = V calls on no label: normal beats are not labelled, so beats and extra detections cannot be separated (split NOT_MEASURABLE)"
    return o


def report():
    val, res = json.loads(Path("benchmarks/r7_validity.json").read_text()), {}
    for part, recs in records().items():
        if not val[part]["pass"]:
            res[part] = "INVALID BENCHMARK: no model result"
            continue
        rows = {}
        for r in recs:
            z = np.load(OUT / part / f"{r}.npz")
            rows[r] = af_part(z, *labels(part, r)) if part == "L7-AF" else beats_part(part, z, *labels(part, r))
        res[part] = {"summary": summarise(part, rows), "per_patient": rows}
    v, a = res["L7-V"]["summary"]["all"]["V_recall"], res["L7-AF"]["summary"]
    res["targets"] = {"V_recall >= 0.80 (lower bound)": [v["lo"] >= 0.80, v], "AF false-S <= 0.20 (upper bound)": [a["AF_all"]["hi"] <= 0.20, a["AF_all"]],
                      "AF false-S near boundary <= 0.25 (upper bound)": [a["AF_near10"]["hi"] <= 0.25, a["AF_near10"]], "nsrdb false V/h against 10 (descriptive)": res["L7-N"]["summary"]["all"]["false_V_per_h"]}
    Path("results/r7/final_l7.json").write_text(json.dumps(res, indent=1, default=lambda x: x.item()))
    f = lambda d: f"{d['est']:.3f} ({d['lo']:.3f}-{d['hi']:.3f}, n={d['patients']})" if isinstance(d, dict) and not isinstance(d["est"], str) else "NOT_MEASURABLE"
    for p in res:
        if p != "targets":
            for k, x in res[p]["summary"].items():
                print(p, k, f(x) if isinstance(x, dict) and "est" in x else {q: f(w) for q, w in x.items() if isinstance(w, dict) and "est" in w} if isinstance(x, dict) else x)
                if isinstance(x, dict) and "counts" in x:
                    print("    ", x["counts"], {q: f(w) for q, w in x["per_h"].items()})
    print({k: v[0] if isinstance(v, list) else f(v) for k, v in res["targets"].items()})


def smoke():
    """Code path on development records only (mitdb 208 for beats, 201 for AF)."""
    import wfdb
    from scripts.benchmark_r7 import AAMI
    pred = Predictor.load("models")
    r = wfdb.rdrecord("data/mitdb/208", channels=[0]); a = wfdb.rdann("data/mitdb/208", "atr")
    k = [i for i, s in enumerate(a.symbol) if s in AAMI]
    z = predict(r.p_signal[:, 0], r.fs, pred)
    t, c = np.asarray(a.sample)[k] / r.fs, np.array([AAMI[a.symbol[i]] for i in k])
    s = summarise("L7-N", {"x": beats_part("L7-N", z, t, c)})
    print(s["all"]["V_recall"], s["all"]["counts"], s["heavy"]["V_recall"])
    z = predict(wfdb.rdrecord("data/mitdb/201", channels=[0]).p_signal[:, 0], 360, pred)
    a = wfdb.rdann("data/mitdb/201", "atr")
    ch = [(q / 360, n.strip("\x00 ")) for q, n in zip(a.sample, a.aux_note) if n.startswith("(")]
    ep = [(x, y) for (x, n), (y, _) in zip(ch, [*ch[1:], (np.inf, "")]) if n == "(AFIB"]
    q = af_part(z, np.array([e[0] for e in ep]), np.array([e[1] for e in ep]))
    print(q); print(summarise("L7-AF", {"x": q})["AF_near10"])


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 2)
    else:
        {"report": report, "smoke": smoke}[sys.argv[1]]()
