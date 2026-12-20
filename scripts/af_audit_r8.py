"""Round-8 Track B gate (ROUND8_PROTOCOL.md section 8): how much usable AF training data exists outside consumed sets?
Counts labels only; no model, no signal. icentia: label files of 1,000 patients NOT in the round-6 sample (seed 8).
Usage: python -m scripts.af_audit_r8"""
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, evalr7 as E
from scripts.benchmark_r6 import AAMI, AF_RHYTHMS, DBS
from scripts.download_r8 import get, store

N, SEED, NEAR = 1000, 8, 10
NEED = {"patients_with_AF": 30, "boundaries": 200, "patients_with_boundary": 20, "S_near_boundary": 100, "patients_S_near_boundary": 10}


def count(y, af):
    """One record: y AAMI class, af 0/1 per beat."""
    since, to, ln = E.af_distance(af)
    near = np.minimum(since, to) < NEAR
    ep = ln[(af == 1) & ((since == 0) | (np.arange(len(af)) == 0))] if len(af) else np.zeros(0)
    return {"af_beats": int(af.sum()), "boundaries": int((np.diff(af) != 0).sum()), "S": int((y == 1).sum()), "S_in_AF": int(((y == 1) & (af == 1)).sum()),
            "S_near": int(((y == 1) & near).sum()), "episodes": [int(v) for v in ep]}


def pool(by_pat):
    P = list(by_pat.values()); s = lambda k: sum(r[k] for p in P for r in p); n = lambda k, m=1: sum(sum(r[k] for r in p) >= m for p in P)
    ep = [e for p in P for r in p for e in r["episodes"]]
    o = {"patients": len(P), "patients_with_AF": n("af_beats", 100), "AF_beats": s("af_beats"), "boundaries": s("boundaries"), "patients_with_boundary": n("boundaries"),
         "S": s("S"), "S_in_AF": s("S_in_AF"), "S_near_boundary": s("S_near"), "patients_S_near_boundary": n("S_near"), "episodes": len(ep),
         "episode_beats_quartiles": [float(v) for v in np.percentile(ep, [25, 50, 75])] if ep else None}
    o["meets_gate"] = all(o[k] >= v for k, v in NEED.items())
    return o


def icentia():
    import wfdb
    url, root = DBS["icentia"]
    used = {p["record"].split("/")[1] if isinstance(p, dict) else p.split("/")[1] for p in _used()}
    segs = {}
    for l in open(root / "SHA256SUMS.txt"):
        k = l.split()[-1]
        if k.endswith(".atr"):
            segs.setdefault(k.split("/")[1], []).append(k[:-4])
    pats = sorted(set(segs) - used)
    rng = random.Random(SEED)
    pick = [rng.choice(sorted(segs[p])) for p in rng.sample(pats, N)]
    out = Path("data/icentia11k_labels_r8")
    def fetch(r):
        for e in ("atr", "hea"):
            if not (out / f"{r}.{e}").exists():
                store(out / f"{r}.{e}", get(url + f"{r}.{e}"))
    with ThreadPoolExecutor(32) as ex:
        list(ex.map(fetch, pick))
    res = {}
    for r in pick:
        a = wfdb.rdann(str(out / r), "atr"); cur, y, af = "", [], []
        for s, n in zip(a.symbol, a.aux_note):
            if s == "+" and n:
                cur = n.strip("\x00 ()")
            elif s in AAMI:
                y.append(AAMI[s]); af.append(int(cur in AF_RHYTHMS))
        res[r.split("/")[1]] = [count(np.array(y, int), np.array(af, int))]
    return res


def _used():
    s = json.loads(Path("benchmarks/r6_selection.json").read_text())
    s = s.get("icentia", s)
    return s if isinstance(s, list) else s.get("records") or list(s.values())


def main():
    out = {"gate": NEED}
    b, rh = np.load("data/cache/beats.npz"), {d: np.load(f"data/cache/pool_{d}.npz") for d in ("mitdb",)}
    r0 = {str(r): [count(b["y"][b["rec"] == r], np.isin(rh["mitdb"]["rhythm"][b["rec"] == r], ["AFIB", "AFL"]).astype(int))] for r in data.DS1}
    sv = np.load("data/cache/pool_svdb.npz")
    r0.update({f"sv{r}": [count(sv["y"][sv["rec"] == r], np.isin(sv["rhythm"][sv["rec"] == r], ["AFIB", "AFL"]).astype(int))] for r in np.unique(sv["rec"])})
    out["CORE"] = pool(r0)
    for db in ("nh", "long"):
        R = {}
        for p in sorted(Path(f"data/cache/devext/{db}").glob("*.npz")):
            d = np.load(p)
            R[p.stem] = [count(d["sym"][d["strip"] == s].astype(int), d["af"][d["strip"] == s].astype(int)) for s in np.unique(d["strip"])]
        out[db.upper()] = pool(R)
    out["NH"]["note"] = "A labels unreliable (amendment A-NH, round 4): S counts cannot be used"; out["NH"]["meets_gate"] = False
    R = {}
    for p in sorted(Path("data/cache/r7/afdb").glob("*.npz")):
        a = np.load(p)["rhythm"]; a = a[a >= 0]
        R[p.stem] = [count(np.zeros(len(a), int), a)]
    out["AFDB"] = {**pool(R), "S": "no beat labels", "S_in_AF": "no beat labels", "S_near_boundary": "NOT_MEASURABLE", "patients_S_near_boundary": "NOT_MEASURABLE", "meets_gate": False}
    out["ICENTIA_unused_patients"] = pool(icentia())
    out["track_B_starts"] = any(v.get("meets_gate") for v in out.values() if isinstance(v, dict))
    Path("results/r8/af_audit.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
