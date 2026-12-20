"""Round-8 development evaluation, end to end through the app pipeline (ROUND8_PROTOCOL.md sections 5 and 6).
Every candidate runs the real pipeline code with its own gate states; CORE and NH patients are scored by the G3 model that
did not see them. One row of counts per patient and stratum -> results/r8/dev_<part>.json.
Usage: python -m scripts.eval_r8 core|injected|nh|long [--workers N]
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np

from rhythmcheck import data, dsp, metrics, pipeline as P, validity as Q
from scripts.corrupt_r8 import NO_ECG, corrupt

C8, RES, TOL = Path("data/cache/r8"), Path("results/r8"), int(0.15 * data.FS)
NAMES = ("S2", "G1", "G2", "G3_0", "G3_1", "G3_2")
KEYS = ("hours", "ref_N", "ref_V", "ref_S", "true_V", "true_S", "fV_on_N", "fV_on_S", "fV_on_F", "fV_on_Q", "fV_on_extra", "V_on_excluded", "lost_N", "lost_V", "lost_S", "cap_V", "events", "flagged", "invalid_s",
        "V_shown", "conf_N")


class Fixed:
    def __init__(self, st):
        self.st = st

    def states(self, sig, r):
        return self.st


def gates(pid, full=False):
    """{name: Gate} for one patient id (CORE record, or NH subject + 10**6)."""
    import lightgbm as lgb
    f = json.loads((RES / "fit.json").read_text())
    g = {"G1": Q.Gate(f["G1"]["cfg"]), "G2": Q.Gate(f["G2"]["cfg"])}
    for s in range(3):
        v = f["G3"]["seeds"][str(s)]
        k = "full" if full else v["fold_of"][str(pid)]
        g[f"G3_{s}"] = Q.Gate({**f["G1"]["cfg"], "theta": v["theta_full"] if full else v["theta_folds"][k]}, lgb.Booster(model_file=str(C8 / f"g3_{s}_{k}.txt")))
    return g


def run_all(raw, fs, pred, G):
    """{name: Analysis} with classification shared between candidates that keep the same events."""
    s = dsp.preprocess(raw, fs); r = dsp.detect_beats(s)
    memo, real = {}, P._classify
    def cached(s_, fs_, r_, pr, ag, w, gap):
        k = r_.tobytes()
        if k not in memo:
            memo[k] = real(s_, fs_, r_, pr, ag, [], gap)
        return memo[k]
    gap = np.zeros(1, bool)
    F, ref = Q.relative(Q.cell_features(s, r)[1])
    P._classify = cached
    try:
        out = {"S2": cached(s, fs, r, pred, None, [], gap)}
        for n, g in G.items():
            out[n] = P._gated(s, fs, r, pred, None, Fixed(Q.decide(F, ref is not None, g.cfg, g.model)), True, [], gap)
    finally:
        P._classify = real
    return out, s


def row(a, n, ref, y, excl=(), span=None):
    """Counts for one recording. ref: reference samples at 360 Hz, y: AAMI class. span: (start_s, end_s) -> only there."""
    B = a.beats
    det = B["sample"].to_numpy(np.int64) if len(B) else np.zeros(0, np.int64)
    c = B["class"].to_numpy() if len(B) else np.zeros(0, "U1")
    fl = B["needs_review"].to_numpy(bool) if len(B) else np.zeros(0, bool)
    bad = np.zeros(n, bool)
    for x, z, _ in a.invalid:
        bad[int(x * data.FS):int(np.ceil(z * data.FS))] = True
    keep = np.ones(len(det), bool) if span is None else (det > span[0] * data.FS) & (det < span[1] * data.FS)
    lab = np.full(len(det), -1)
    o = dict.fromkeys(KEYS, 0)
    if len(ref):
        ri, di = metrics.match_peaks(ref, det, TOL) if len(det) else (np.zeros(0, int), np.zeros(0, int))
        lab[di] = y[ri]
        inv = bad[np.minimum(ref, n - 1)]
        seen = np.zeros(len(ref), bool); seen[ri] = fl[di]
        for k, nm in ((0, "N"), (1, "S"), (2, "V")):
            o[f"ref_{nm}"], o[f"lost_{nm}"] = int((y == k).sum()), int(((y == k) & inv).sum())
        o["cap_V"] = int(((y == 2) & (inv | seen)).sum())
    V = (c == "V") & keep
    ex = np.isin(lab, excl)
    o["true_V"], o["true_S"], o["V_on_excluded"] = int((V & (lab == 2)).sum()), int(((c == "S") & (lab == 1)).sum()), int((V & ex).sum())
    for k, nm in ((0, "N"), (1, "S"), (3, "F"), (4, "Q"), (-1, "extra")):
        o[f"fV_on_{nm}"] = int((V & ~ex & (lab == k)).sum())
    m = bad if span is None else bad[int(span[0] * data.FS):int(span[1] * data.FS)]
    o.update(hours=len(m) / data.FS / 3600, events=int(keep.sum()), flagged=int((fl & keep).sum()), invalid_s=float(m.sum() / data.FS), V_shown=int(V.sum()), conf_N=int(((c == "N") & ~fl & keep).sum()))
    return o


def add(a, b):
    return {k: a[k] + b[k] for k in a} if a else b


def _core(job):
    db, rec = job
    raw, fs, _, smp, y, _ = data.load_annotated(Path("data") / db / str(rec))
    A, s = run_all(raw, fs, P.Predictor.load("models"), gates(rec))
    return {f"CORE|{rec}": {n: row(a, len(s), np.round(smp * data.FS / fs).astype(int), y) for n, a in A.items()}}


def _inj(job):
    db, rec = job
    raw, fs, *_ = data.load_annotated(Path("data") / db / str(rec))
    raw, pred, G, out = raw[:int(600 * fs)], P.Predictor.load("models"), gates(rec), {}
    for kind in (*NO_ECG, "whole_residue"):
        a, b = (0, 600) if kind == "whole_residue" else (240, 420)
        x = corrupt(raw, fs, "off_residue" if kind == "whole_residue" else kind, int(a * fs), int(b * fs), np.random.default_rng(int(rec)))
        A, s = run_all(x, fs, pred, G)
        out[f"{kind}|{rec}"] = {n: row(z, len(s), np.zeros(0, int), np.zeros(0, int), span=(a + 1, b - 1)) for n, z in A.items()}
    return out


def _nh(sub):
    import wfdb
    d, pred, G, out = np.load(f"data/cache/devext/nh/{sub}.npz"), P.Predictor.load("models"), gates(int(sub) + 10**6), {}
    st, q = d["strip"], d["qual"]
    from scripts.devext_r4 import QUAL
    import re
    for p in sorted(Path("data/nhdb/wfdb_files").glob(f"{sub}-*.hea")):
        r = wfdb.rdrecord(str(p.with_suffix("")))
        m = st == int(p.stem.replace("-", ""))
        A, s = run_all(r.p_signal[:, 0].astype(np.float32), r.fs, pred, G)
        k = f"NH_{('clean', 'N1', 'N2')[QUAL[re.search(r'CLASS:(\w+)', ' '.join(r.comments)).group(1)]]}|{int(sub)}"
        out[k] = {n: add(out.get(k, {}).get(n), row(a, len(s), d["ref_s"][m], d["sym"][m].astype(int), (1,))) for n, a in A.items()}
    return out


def _long(rec):
    raw, fs, _, smp, y, _ = data.load_annotated(Path("data/ltdb") / rec)
    A, s = run_all(raw, fs, P.Predictor.load("models"), gates(0, True))
    out = {f"LONG|{rec}": {n: row(a, len(s), np.round(smp * data.FS / fs).astype(int), y) for n, a in A.items()}}
    if rec == "14149":  # listed dead tail, reported on its own
        out["LONGDEAD|14149"] = {n: row(a, len(s), np.zeros(0, int), np.zeros(0, int), span=(83511, len(s) / data.FS)) for n, a in A.items()}
    return out


if __name__ == "__main__":
    part, t0 = sys.argv[1], time.time()
    w = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    core = [("mitdb", r) for r in data.DS1] + [("svdb", int(p.stem)) for p in sorted(Path("data/svdb").glob("*.hea"))]
    fn, jobs = {"core": (_core, core), "injected": (_inj, core), "nh": (_nh, sorted({p.name.split("-")[0] for p in Path("data/nhdb/wfdb_files").glob("*.hea")})),
                "long": (_long, sorted(p.stem for p in Path("data/ltdb").glob("*.hea")))}[part]
    out = {}
    with ProcessPoolExecutor(w) as ex:
        for i, o in enumerate(ex.map(fn, jobs)):
            out.update(o)
            print(part, i + 1, "/", len(jobs), round(time.time() - t0), "s", flush=True)
    (RES / f"dev_{part}.json").write_text(json.dumps(out))
