"""Round-7 audit diagnostics (development data only: NH, LONG). Describes S2's failure paths; fits nothing.

  s2cache  : deployed S2's raw probabilities at reference and detector positions -> data/cache/r7/s2_{nh,long}.npz
  noise    : where extra detections come from and which event features separate them from true beats
  baseline : S2 under the Round-7 false-V definitions with patient-bootstrap intervals
  afdb     : S calls and p_af by distance to an AF boundary on AFDB (no beat types: S calls inside AF are false by convention)
  aftrans  : S calls on reference N beats by distance to an AF boundary (NH strips with mixed rhythm)
Usage: python -m scripts.audit_r7 s2cache|noise|aftrans|afdb|baseline
"""
import json
import sys
from pathlib import Path

import numpy as np

from rhythmcheck import data, evalr7 as E, events, features as F, model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r4 as R4
from scripts.devext_r4 import load as load_ext

C7, RES = Path("data/cache/r7"), Path("results/r7")


def s2cache():
    pred = Predictor.load("models")
    for db in ("nh", "long"):
        d, o = load_ext(db), {}
        for mode, W, X, u, s in (("ref", "ref_wave", "ref_feat", "unit", "strip"), ("det", "det_wave", "det_feat", "det_unit", "det_strip")):
            _, pc = R4._ext_inputs(db, mode, pred, pred.cnn)
            g = d[u].astype(np.int64) * 10**9 + d[s]
            P = np.zeros((len(g), M.K), np.float32); paf = np.zeros(len(g), np.float32)
            b = np.flatnonzero(np.diff(g, prepend=g[0] - 1))
            for i0, i1 in zip(b, [*b[1:], len(g)]):
                Xi = pred.inputs(d[X][i0:i1], d[W][i0:i1].astype(np.float32))
                P[i0:i1] = (M.proba(pred.lgbm, Xi[:, pred.lgbm_cols()]) + pc[i0:i1]) / 2
                paf[i0:i1] = Xi[:, len(F.FEATURE_NAMES)]
            o[f"p_{mode}"], o[f"paf_{mode}"] = P, paf
        np.savez(C7 / f"s2_{db}.npz", **o)
        print(db, "S2 cached", o["p_det"].shape, flush=True)


def auc(s, pos):
    from scipy.stats import rankdata
    r, n1 = rankdata(s), int(pos.sum())
    n0 = len(s) - n1
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None


def det_labels(d):
    y = np.full(len(d["det_s"]), -1); y[d["match_det"]] = d["sym"][d["match_ref"]]
    return y


def noise():
    out = {}
    for db in ("nh", "long"):
        if not (C7 / f"ev_{db}.npz").exists():
            continue
        d, s2, ev = load_ext(db), np.load(C7 / f"s2_{db}.npz"), np.load(C7 / f"ev_{db}.npz")["ev"]
        y, pr = det_labels(d), s2["p_det"].argmax(1)
        g = d["det_unit"].astype(np.int64) * 10**9 + d["det_strip"]
        gr = d["unit"].astype(np.int64) * 10**9 + d["strip"]
        OFF = 10**9  # separate segments on one axis to search nearest reference beats
        gi = {v: i for i, v in enumerate(np.unique(np.concatenate([g, gr])))}
        ax = lambda gg, s: np.array([gi[v] for v in gg], np.int64) * OFF + s
        rs, ds = ax(gr, d["ref_s"]), ax(g, d["det_s"])
        o = np.argsort(rs, kind="stable"); rs, rsym = rs[o], d["sym"][o]
        j = np.clip(np.searchsorted(rs, ds), 1, len(rs) - 1)
        near = np.where(np.abs(rs[j] - ds) < np.abs(ds - rs[j - 1]), j, j - 1)
        dist = (ds - rs[near]) / data.FS
        sq = dict(zip(d["strip"], d["qual"]))
        q = np.array([sq.get(s, 9) for s in d["det_strip"]]) if db == "nh" else np.zeros(len(y), int)
        for qc, nm in ((0, "clean"), (1, "N1"), (2, "N2")):
            m = q == qc
            if not m.any():
                continue
            ex = m & (y < 0)
            r = {"detections": int(m.sum()), "extra": int(ex.sum()), "extra_called": np.bincount(pr[ex], minlength=5).tolist(),
                 "matched_by_class": np.bincount(y[m & (y >= 0)], minlength=5).tolist(),
                 "V_calls": int((m & (pr == 2)).sum())}
            same = np.diff(g, prepend=-1) == 0
            prev_ex = np.concatenate([[False], (y[:-1] < 0)]) & same
            r["extra_preceded_by_extra"] = float(prev_ex[ex].mean())
            a = np.abs(dist[ex]); sg = dist[ex]
            r["extra_dist_to_nearest_ref_s"] = {"0.15-0.25": float(((a > 0.15) & (a <= 0.25)).mean()), "0.25-0.45": float(((a > 0.25) & (a <= 0.45)).mean()),
                                                "0.45-1": float(((a > 0.45) & (a <= 1)).mean()), ">1 (no ref beat near)": float((a > 1).mean()), "<=0.15 (duplicate)": float((a <= 0.15).mean())}
            r["extra_V_nearest_ref_class"] = np.bincount(rsym[near[ex & (pr == 2)]], minlength=5).tolist()
            r["extra_V_after_ref"] = float((dist[ex & (pr == 2)] > 0).mean()) if (ex & (pr == 2)).any() else None
            real = m & (y >= 0)
            r["auc_extra_vs_matched"] = {n: auc(ev[ex | real][:, k], (y < 0)[ex | real]) for k, n in enumerate(events.EVENT_NAMES)}
            vc = m & (pr == 2) & ((y == 2) | (y < 0))
            r["auc_extraV_vs_trueV"] = {n: auc(ev[vc][:, k], (y < 0)[vc]) for k, n in enumerate(events.EVENT_NAMES)}
            out[f"{db}_{nm}"] = r
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "audit_noise.json").write_text(json.dumps(out, indent=1))
    for k, r in out.items():
        print("==", k)
        for a, b in r.items():
            print("  ", a, {x: (None if v is None else round(v, 3)) for x, v in b.items()} if isinstance(b, dict) else b)


def aftrans():
    d, s2 = load_ext("nh"), np.load(C7 / "s2_nh.npz")
    pr, y = s2["p_ref"].argmax(1), d["sym"].astype(int)
    g = d["unit"].astype(np.int64) * 10**9 + d["strip"]
    b = np.flatnonzero(np.diff(g, prepend=g[0] - 1))
    mixed, near = 0, np.full(len(g), 10**6)
    for i0, i1 in zip(b, [*b[1:], len(g)]):
        ch = np.flatnonzero(np.diff(d["af"][i0:i1].astype(int)))
        if len(ch):
            mixed += 1
            near[i0:i1] = np.abs(np.arange(i1 - i0)[:, None] - (ch + 0.5)[None]).min(1)
    ok = (y == 0) & (d["qual"] <= 1)
    out = {"mixed_strips": mixed, "strips": len(b)}
    for nm, m in (("stable AF", d["af"] & (near > 10)), ("AF <=10 beats of boundary", d["af"] & (near <= 10)),
                  ("non-AF <=10 beats of boundary", ~d["af"] & (near <= 10)), ("stable non-AF", ~d["af"] & (near > 10))):
        n = int((m & ok).sum())
        out[nm] = {"n_beats_N": n, "false_S": float((pr[m & ok] == 1).mean()) if n else "NOT_MEASURABLE", "p_af_mean": float(s2["paf_ref"][m & ok].mean()) if n else None}
    (RES / "audit_aftrans_nh.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))


def hours_by_unit(db, d):
    """Recorded hours per unit (NH: per subject and quality stratum, from the strip headers)."""
    if db == "long":
        return {int(u): float((d["ref_s"][d["unit"] == u].max() - d["ref_s"][d["unit"] == u].min()) / data.FS / 3600) for u in np.unique(d["unit"])}
    import re
    import wfdb
    from scripts.devext_r4 import QUAL
    f = C7 / "nh_hours.json"
    if not f.exists():
        h = {}
        for p in Path("data/nhdb/wfdb_files").glob("*.hea"):
            hd = wfdb.rdheader(str(p.with_suffix("")))
            k = f"{int(p.stem.split('-')[0])}|{QUAL[re.search(r'CLASS:(\w+)', ' '.join(hd.comments)).group(1)]}"
            h[k] = h.get(k, 0) + hd.sig_len / hd.fs / 3600
        f.write_text(json.dumps(h))
    return {tuple(map(int, k.split("|"))): v for k, v in json.loads(f.read_text()).items()}


def v_tables(db, d, is_v):
    """{stratum: per-unit attribution rows} for a final V-call vector over the detections."""
    y, hrs = det_labels(d), hours_by_unit(db, d)
    if db == "long":
        return {"LONG": {int(u): E.v_summary(y[d["det_unit"] == u], is_v[d["det_unit"] == u], (d["sym"][d["unit"] == u] == 2).sum(), hrs[int(u)])
                         for u in np.unique(d["unit"])}}
    sq = dict(zip(d["strip"], d["qual"]))
    qd = np.array([sq.get(s, 9) for s in d["det_strip"]])
    out = {}
    for q, nm in ((0, "NH_clean"), (1, "NH_N1"), (2, "NH_N2")):
        out[nm] = {}
        for u in sorted({k[0] for k in hrs if k[1] == q}):
            m = (d["det_unit"] == u) & (qd == q)
            out[nm][u] = E.v_summary(y[m], is_v[m], ((d["unit"] == u) & (d["qual"] == q) & (d["sym"] == 2)).sum(), hrs[(u, q)], excluded=(1,))
    return out


def pool(rows):
    a = {b: sum(r[b] for r in rows.values()) for b in (*E.BUCKETS, "ref_V", "hours")}
    false = sum(a[b] for b in E.BUCKETS if b.startswith("false"))
    ks = list(rows)
    arr = lambda f: np.array([f(rows[k]) for k in ks], float)
    nf = lambda r: sum(r[b] for b in E.BUCKETS if b.startswith("false"))
    return {**a, "V_recall": E.cluster_bootstrap(arr(lambda r: r["true_V"]), arr(lambda r: r["ref_V"])),
            "V_precision": E.rate(a["true_V"], a["true_V"] + false),
            "false_V_per_h": E.cluster_bootstrap(arr(nf), arr(lambda r: r["hours"])),
            **{f"{b}_per_h": a[b] / a["hours"] for b in E.BUCKETS if b.startswith("false")}}


def baseline():
    """S2 under the Round-7 false-V definitions, plus the count of S labels near AF boundaries (CORE)."""
    out = {}
    for db in ("nh", "long"):
        d = load_ext(db)
        for k, rows in v_tables(db, d, np.load(C7 / f"s2_{db}.npz")["p_det"].argmax(1) == 2).items():
            out[k] = pool(rows)
    b, rh = np.load("data/cache/beats.npz"), np.load("data/cache/pool_mitdb.npz")["rhythm"]
    n = {"S_in_AF": 0, "S_nonAF_<=10_of_boundary": 0, "N_in_AF_<=10": 0, "V_in_AF": 0}
    for r in data.DS1:
        i = b["rec"] == r
        a, y = np.isin(rh[i], ["AFIB", "AFL"]).astype(int), b["y"][i]
        s, t, _ = E.af_distance(a)
        near = np.minimum(s, t) < 10
        n["S_in_AF"] += int(((y == 1) & (a == 1)).sum()); n["S_nonAF_<=10_of_boundary"] += int(((y == 1) & (a == 0) & near).sum())
        n["N_in_AF_<=10"] += int(((y == 0) & (a == 1) & near).sum()); n["V_in_AF"] += int(((y == 2) & (a == 1)).sum())
    out["DS1_transition_label_counts"] = n
    (RES / "baseline_s2.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def afdb():
    """S2 S-call rate and p_af against distance to the AF boundary (record-fold AF model, see afdb_r7)."""
    pred, rows = Predictor.load("models"), []
    for p in sorted((C7 / "afdb").glob("*.npz")):
        d = np.load(p); rh = d["rhythm"]
        pr = ((M.proba(pred.lgbm, d["X"][:, pred.lgbm_cols()]) + d["cnn"]) / 2).argmax(1)
        ok = rh >= 0
        since, to, ln = E.af_distance(rh[ok])
        rows.append((np.full(ok.sum(), int(p.stem)), rh[ok], since, to, ln, pr[ok], d["X"][ok][:, len(F.FEATURE_NAMES)]))
    rec, rh, since, to, ln, pr, paf = (np.concatenate(v) for v in zip(*rows))
    out = {"records": int(len(np.unique(rec))), "beats": int(len(rh)), "episodes": int(((rh == 1) & (since == 0)).sum())}
    def cell(m):
        if not m.any():
            return "NOT_MEASURABLE"
        pu = [float((pr[m & (rec == r)] == 1).mean()) for r in np.unique(rec[m])]
        return {"n": int(m.sum()), "records": len(pu), "S_call_rate": float((pr[m] == 1).mean()), "median_record_rate": float(np.median(pu)),
                "p_af_mean": float(paf[m].mean()), "p_af<0.5": float((paf[m] < 0.5).mean())}
    for st, nm in ((1, "AF"), (0, "nonAF")):
        for lo, hi in ((0, 5), (5, 10), (10, 20), (20, 40), (40, 80)):
            out[f"{nm} {lo}-{hi} beats after boundary"] = cell((rh == st) & (since >= lo) & (since < hi))
            out[f"{nm} {lo}-{hi} beats before boundary"] = cell((rh == st) & (to >= lo) & (to < hi))
        out[f"{nm} stable (>=80)"] = cell((rh == st) & (np.minimum(since, to) >= 80))
    for lo, hi in ((0, 30), (30, 100), (100, 1000), (1000, 10**9)):
        out[f"AF episodes of {lo}-{hi} beats"] = cell((rh == 1) & (ln >= lo) & (ln < hi))
    (RES / "audit_afdb.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, {a: round(b, 3) for a, b in v.items()} if isinstance(v, dict) else v)


if __name__ == "__main__":
    RES.mkdir(parents=True, exist_ok=True)
    {"s2cache": s2cache, "noise": noise, "aftrans": aftrans, "afdb": afdb, "baseline": baseline}[sys.argv[1]]()
