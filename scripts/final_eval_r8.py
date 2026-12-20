"""Round 8, locked benchmark L8 (research/DATASET_RESERVATION_R8.md, project_memory/ROUND8_PROTOCOL.md section 7).

  python -m scripts.final_eval_r8 manifest      checksums, headers, overlap with edb, positions-only detector check; no class is read
  python -m scripts.final_eval_r8 run <part>    part = C | Q | V. Refuses without benchmarks/r8_pick.json, or if raw output exists
  python -m scripts.final_eval_r8 report        patient-level results and conditions X1-X5 from the saved per-recording counts

Both arms go through pipeline.analyze with the files in models/ (S2) and, for the pick, the gate named in r8_pick.json.
"""
import hashlib
import io
import json
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, metrics, validity as Q
from rhythmcheck.evalr7 import NOT_MEASURABLE, cluster_bootstrap as boot
from rhythmcheck.pipeline import Predictor, analyze
from scripts.download_r8 import BLOCK_H

QD, VD, CD, RAW, BM = Path("data/butqdb"), Path("data/ltstdb"), Path("data/cinc2017"), Path("results/r8/l8_records"), Path("benchmarks")
TOL, FAR = int(0.15 * data.FS), 3 * data.FS
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---- readers -------------------------------------------------------------------------------------------------------
def read212(b, ns):
    """Raw format-212 bytes -> [frames, ns] integers."""
    b = np.frombuffer(b, np.uint8)
    b = b[:len(b) // 3 * 3].reshape(-1, 3).astype(np.int16)
    x = np.empty(len(b) * 2, np.int16)
    x[0::2], x[1::2] = b[:, 0] | ((b[:, 1] & 15) << 8), b[:, 2] | ((b[:, 1] >> 4) << 8)
    x[x > 2047] -= 4096
    return x[:len(x) // ns * ns].reshape(-1, ns)


def lt_header(rec):
    L = (VD / f"{rec}.hea").read_text(errors="replace").splitlines()
    f = L[0].split(); ns = int(f[1])
    s = [x.split() for x in L[1:1 + ns]]
    names = [" ".join(x[8:]) for x in s]
    ch = next((names.index(k) for k in ("MLII", "II") if k in names), 0)
    return {"ns": ns, "fs": float(f[2].split("/")[0]), "frames": int(f[3]), "ch": ch, "lead": names[ch], "gain": float(s[ch][2].split("/")[0].split("(")[0]),
            "zero": int(s[ch][4]), "edb": "European" in "\n".join(L)}


def lt_block(rec, part):
    """(signal in mV, fs, first frame)."""
    h = lt_header(rec)
    m = int(BLOCK_H * 3600 * h["fs"]); f0 = 0 if part == "first" else (h["frames"] - m) // 2 * 2
    x = read212((VD / f"{rec}_{part}1h.dat").read_bytes(), h["ns"])[:, h["ch"]]
    return ((x - h["zero"]) / h["gain"]).astype(np.float32), h["fs"], f0


def lt_beats(rec):
    import wfdb
    a = wfdb.rdann(str(VD / rec), "atr")
    k = [i for i, s in enumerate(a.symbol) if s in data.AAMI]
    return np.asarray(a.sample)[k], np.array([data.AAMI[a.symbol[i]] for i in k], int)


def but_signal(rec):
    f = (QD / rec / f"{rec}_ECG.hea").read_text().splitlines()[1].split()
    g, z = f[2].split("/")[0].split("(")
    x = np.fromfile(QD / rec / f"{rec}_ECG.dat", "<i2").astype(np.float32)
    return (x - float(z.rstrip(")"))) / float(g) / 1000, 1000.0  # uV -> mV


def but_intervals(rec):
    """Consensus rows [(first sample, last sample, class)]; the file lists three experts and then the consensus."""
    import csv
    out = []
    for r in csv.reader(open(QD / rec / f"{rec}_ANN.csv")):
        assert len(r) == 12, (rec, len(r))
        if r[9].strip():
            out.append((int(float(r[9])), int(float(r[10])), int(float(r[11]))))
    return out


def cinc():
    import scipy.io as sio
    z = zipfile.ZipFile(CD / "training2017.zip")
    for n in sorted(x for x in z.namelist() if x.endswith(".mat")):
        yield Path(n).stem, sio.loadmat(io.BytesIO(z.read(n)))["val"][0].astype(np.float32) / 1000


# ---- manifest: nothing here reads a class ----------------------------------------------------------------------------
def manifest():
    import wfdb
    r = wfdb.rdrecord("data/mitdb/100", physical=False)
    assert np.array_equal(read212(Path("data/mitdb/100.dat").read_bytes(), 2)[:r.sig_len], r.d_signal)
    edb = {p.stem: np.diff(np.asarray(wfdb.rdann(str(p.with_suffix("")), "atr").sample)) for p in sorted(Path("data/edb").glob("*.atr"))}
    key = lambda d: {d[i:i + 12].tobytes() for i in range(len(d) - 12)}
    K = {k: key(v.astype(np.int64)) for k, v in edb.items()}
    V = {}
    for p in sorted(VD.glob("*.hea")):
        rec = p.stem; h = lt_header(rec); s = np.diff(np.asarray(wfdb.rdann(str(VD / rec), "atr").sample)).astype(np.int64)
        mine = key(s); hit = {k: len(mine & v) for k, v in K.items()}; k = max(hit, key=hit.get)
        shared = hit[k] >= 50  # 12 successive identical intervals at 4 ms, fifty times over
        V[rec] = {**h, "best_edb": k, "shared_interval_runs": hit[k], "used": not (h["edb"] or shared)}
    print("edb overlap:", {r: (v["best_edb"], v["shared_interval_runs"], "header" if v["edb"] else "") for r, v in V.items() if v["edb"] or v["shared_interval_runs"] > 5})
    files = sorted([*QD.rglob("*.*"), *VD.glob("*.*"), *CD.glob("*.*")])
    files = [p for p in files if p.is_file() and not p.name.endswith(".part")]
    o = {"L8-V": V, "L8-Q": sorted(p.name for p in QD.iterdir() if p.is_dir()), "L8-C": len([n for n in zipfile.ZipFile(CD / "training2017.zip").namelist() if n.endswith(".mat")]),
         "sha256": {p.as_posix(): sha(p) for p in files}}
    (BM / "r8_reservation.json").write_text(json.dumps(o, indent=1))
    print("L8-V used", sum(v["used"] for v in V.values()), "of", len(V), "| L8-Q", len(o["L8-Q"]), "| L8-C", o["L8-C"], "| files", len(files))


def _det(rec):
    """Positions only: share of annotated beats found by the detector, and their median offset."""
    pos, _ = lt_beats(rec); n = f = 0; off = []
    for part in ("first", "last"):
        x, fs, f0 = lt_block(rec, part)
        ref = np.round((pos[(pos >= f0) & (pos < f0 + len(x))] - f0) * data.FS / fs).astype(int)
        d = dsp.detect_beats(dsp.preprocess(x, fs)); ri, di = metrics.match_peaks(ref, d, TOL)
        n += len(ref); f += len(ri); off.append(d[di] - ref[ri])
    return rec, n, f, float(np.median(np.concatenate(off)) / data.FS * 1000)


def detector_check():
    V = json.loads((BM / "r8_reservation.json").read_text())["L8-V"]
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(_det, [r for r, v in V.items() if v["used"]]))
    se = np.array([f / n for _, n, f, _ in R]); off = np.abs([o for *_, o in R])
    o = {"pooled": sum(r[2] for r in R) / sum(r[1] for r in R), "share_subjects_ge_0.95": float((se >= .95).mean()), "share_offset_le_50ms": float((off <= 50).mean()),
         "records": {r: {"beats": n, "se": f / n, "offset_ms": m} for r, n, f, m in R}}
    o["pass"] = o["pooled"] >= 0.99 and o["share_subjects_ge_0.95"] >= 0.90 and o["share_offset_le_50ms"] >= 0.95
    (BM / "r8_detector_check.json").write_text(json.dumps(o, indent=1)); print({k: v for k, v in o.items() if k != "records"})


# ---- run -------------------------------------------------------------------------------------------------------------
_P = {}


def arms():
    """S2, plus the pick. With an empty pick only S2 is described."""
    if not _P:
        p = json.loads((BM / "r8_pick.json").read_text())
        _P["S2"] = (Predictor.load("models"), None)
        if p["pick"] != "S2":
            g = Q.Gate.load(p["gate_dir"]); assert g is not None
            _P[p["pick"]] = (_P["S2"][0], g)
    return _P


def table(a):
    B = a.beats
    if not len(B):
        return np.zeros(0, int), np.zeros(0, "U1"), np.zeros(0, bool)
    return B["sample"].to_numpy(np.int64), B["class"].to_numpy().astype("U1"), B["needs_review"].to_numpy(bool)


def mask(a, n):
    m = np.zeros(n, bool)
    for x, y, _ in a.invalid:
        m[int(x * data.FS):int(np.ceil(y * data.FS))] = True
    return m


def within(a, n, sel):
    """Counts inside the boolean time mask `sel`."""
    s, c, f = table(a); k = sel[np.minimum(s, n - 1)] if len(s) else np.zeros(0, bool)
    return {"seconds": float(sel.sum() / data.FS), "invalid_s": float((mask(a, n) & sel).sum() / data.FS), "events": int(k.sum()), "flagged": int((f & k).sum()),
            "V_shown": int(((c == "V") & k).sum()), "S_shown": int(((c == "S") & k).sum()), "conf_N": int(((c == "N") & ~f & k).sum())}


def _c(job):
    rec, x = job
    out = {}
    for nm, (p, g) in arms().items():
        a = analyze(x, 300.0, p, gate=g); n = len(a.signal); out[nm] = within(a, n, np.ones(n, bool))
    return rec, out


def _q(rec):
    x, fs = but_signal(rec); iv = but_intervals(rec); out = {}
    for nm, (p, g) in arms().items():
        a = analyze(x, fs, p, gate=g); n = len(a.signal); cls = np.zeros(n, np.int8)
        for s, e, k in iv:
            assert 0 <= s <= e <= len(x), (rec, s, e)  # inside the recording
            cls[int(max(0, s - 1) * data.FS / fs):int(e * data.FS / fs)] = k
        out[nm] = {f"class{k}": within(a, n, cls == k) for k in range(4)}; out[nm]["all"] = within(a, n, np.ones(n, bool))
    return rec, out


def _v(job):
    rec, part = job
    x, fs, f0 = lt_block(rec, part); pos, y = lt_beats(rec)
    k = (pos >= f0) & (pos < f0 + len(x)); ref, y = np.round((pos[k] - f0) * data.FS / fs).astype(int), y[k]; out = {}
    for nm, (p, g) in arms().items():
        a = analyze(x, fs, p, gate=g); n = len(a.signal); s, c, f = table(a); m = mask(a, n)
        o = within(a, n, np.ones(n, bool)); ri, di = metrics.match_peaks(ref, s, TOL) if len(s) else (np.zeros(0, int),) * 2
        lab = np.full(len(s), -1); lab[di] = y[ri]
        j = np.searchsorted(ref, s); inf = 10**12
        gap = np.minimum(np.where(j > 0, s - ref[np.maximum(j - 1, 0)], inf), np.where(j < len(ref), ref[np.minimum(j, len(ref) - 1)] - s, inf))
        lab[(lab == -1) & (gap > FAR)] = -2  # no label within 3 s: unlabelled time
        inv = m[np.minimum(ref, n - 1)]; seen = np.zeros(len(ref), bool); seen[ri] = f[di]
        for q, z in enumerate("NSVFQ"):
            o[f"ref_{z}"], o[f"lost_{z}"] = int((y == q).sum()), int(((y == q) & inv).sum())
        for z, w in ((1, "S"), (2, "V")):
            o[f"true_{w}"], o[f"cap_{w}"] = int(((lab == z) & (c == w)).sum()), int(((y == z) & (inv | seen)).sum())
        for q, z in ((0, "N"), (1, "S"), (3, "F"), (4, "Q"), (-1, "extra"), (-2, "unlabelled_time")):
            o[f"V_on_{z}"] = int(((c == "V") & (lab == q)).sum())
        d = np.diff(ref, prepend=0, append=n); o["labelled_s"] = float((n - np.maximum(d - 2 * FAR, 0).sum()) / data.FS)
        out[nm] = o
    return f"{rec}_{part}", out


def run(part):
    assert (BM / "r8_pick.json").exists(), "freeze the pick first"
    assert part != "Q", "L8-Q stays sealed (amendment A-L8)"
    RAW.mkdir(parents=True, exist_ok=True); dst = RAW / f"{part}.json"
    assert not dst.exists(), "L8 is run once"
    res = json.loads((BM / "r8_reservation.json").read_text()); t0 = time.time()
    if part == "V":
        assert json.loads((BM / "r8_detector_check.json").read_text())["pass"], "detector check failed: part V is not run"
    fn, jobs, w = {"C": (_c, cinc(), 5), "Q": (_q, [], 2), "V": (_v, [(r, p) for r, v in res["L8-V"].items() if v["used"] for p in ("first", "last")], 4)}[part]
    out = {}
    with ProcessPoolExecutor(w) as ex:
        for i, (k, o) in enumerate(ex.map(fn, jobs, chunksize=32 if part == "C" else 1)):
            out[k] = o
            if part != "C" or i % 500 == 0:
                print(part, i + 1, k, round(time.time() - t0), "s", flush=True)
    dst.write_text(json.dumps({"pick": json.loads((BM / "r8_pick.json").read_text()), "seconds": time.time() - t0, "records": out}))


# ---- report ------------------------------------------------------------------------------------------------------------
def report():
    import csv
    pick = json.loads((BM / "r8_pick.json").read_text())["pick"]; names = ["S2"] + ([pick] if pick != "S2" else [])
    L = {p: json.loads((RAW / f"{p}.json").read_text())["records"] for p in "QVC" if (RAW / f"{p}.json").exists()}
    out = {"pick": pick}
    def stat(units, get, num, den, scale=1.0, alpha=0.05):
        """{arm: rate with interval, 'diff': paired}. units: {unit: [recordings]}."""
        a = {n: (np.array([sum(num(get(r, n)) for r in v) for v in units.values()], float), np.array([sum(den(get(r, n)) for r in v) for v in units.values()], float) / scale) for n in names}
        o = {n: boot(*a[n], alpha=alpha) for n in names}
        if len(names) > 1:
            o["diff"] = boot(*a[pick], a["S2"], alpha=alpha)
        return o
    group = lambda keys, f: {u: [k for k in keys if f(k) == u] for u in sorted({f(k) for k in keys})}
    if "Q" in L:
        U, o = group(L["Q"], lambda r: r[:3]), {}
        for k in ("class1", "class2", "class3", "class0", "all", "class1+2"):
            ks = ("class1", "class2") if k == "class1+2" else (k,)
            g = lambda r, n, q: sum(L["Q"][r][n][z][q] for z in ks); get = lambda r, n: (r, n)
            S = {q: stat(U, get, lambda x, q=q: g(*x, q), lambda x: g(*x, "seconds"), 1.0 if q == "invalid_s" else 3600.0) for q in ("invalid_s", "V_shown", "S_shown", "conf_N")}
            S["flagged"] = stat(U, get, lambda x: g(*x, "flagged"), lambda x: g(*x, "events"))
            o[k] = {"hours": sum(g(r, "S2", "seconds") for r in L["Q"]) / 3600, "people_with_time": sum(any(g(r, "S2", "seconds") > 0 for r in v) for v in U.values()), **S}
        out["Q"] = o
    if "C" in L:
        lab = dict(csv.reader(open(CD / "REFERENCE-v3.csv"))); o = {}
        for nm, ls in (("N", "N"), ("A", "A"), ("O", "O"), ("N+A+O", "NAO"), ("noisy", "~")):
            U = {r: [r] for r in L["C"] if lab[r] in ls}; get = lambda r, n: L["C"][r][n]
            o[nm] = {"recordings": len(U), "hours": sum(L["C"][r]["S2"]["seconds"] for r in U) / 3600, **{q: stat(U, get, lambda x, q=q: x[q], lambda x: x["seconds"], 1.0 if q == "invalid_s" else 3600.0) for q in ("invalid_s", "V_shown", "S_shown", "conf_N")},
                     "flagged": stat(U, get, lambda x: x["flagged"], lambda x: x["events"])}
        out["C"] = o
    if "V" in L:
        U = group(L["V"], lambda r: r[2:5]); get = lambda r, n: L["V"][r][n]; o = {"subjects": len(U), "recordings": len(L["V"])}
        for z in "NSVF":
            o[f"unavailable_{z}"] = stat(U, get, lambda x, z=z: x[f"lost_{z}"], lambda x, z=z: x[f"ref_{z}"])
        o["unavailable_NSV"] = stat(U, get, lambda x: x["lost_N"] + x["lost_S"] + x["lost_V"], lambda x: x["ref_N"] + x["ref_S"] + x["ref_V"])
        for z in "SV":
            o[f"{z}_recall"] = stat(U, get, lambda x, z=z: x[f"true_{z}"], lambda x, z=z: x[f"ref_{z}"]); o[f"{z}_captured"] = stat(U, get, lambda x, z=z: x[f"cap_{z}"], lambda x, z=z: x[f"ref_{z}"])
        lh = lambda x: x["labelled_s"]
        for z in ("N", "S", "F", "Q", "extra"):
            o[f"V_on_{z}_per_labelled_h"] = stat(U, get, lambda x, z=z: x[f"V_on_{z}"], lh, 3600.0)
        o["V_in_unlabelled_time_per_unlabelled_h"] = stat(U, get, lambda x: x["V_on_unlabelled_time"], lambda x: x["seconds"] - x["labelled_s"], 3600.0)
        o["V_not_on_V_label_per_recorded_h"] = stat(U, get, lambda x: x["V_shown"] - x["true_V"], lambda x: x["seconds"], 3600.0)
        o["V_precision_labelled"] = stat(U, get, lambda x: x["true_V"], lambda x: x["V_shown"] - x["V_on_unlabelled_time"])
        o["time_invalid"] = stat(U, get, lambda x: x["invalid_s"], lambda x: x["seconds"]); o["flagged"] = stat(U, get, lambda x: x["flagged"], lambda x: x["events"])
        o["hours"] = sum(L["V"][r]["S2"]["seconds"] for r in L["V"]) / 3600; o["unlabelled_hours"] = o["hours"] - sum(L["V"][r]["S2"]["labelled_s"] for r in L["V"]) / 3600
        o["reference"] = {z: sum(L["V"][r]["S2"][f"ref_{z}"] for r in L["V"]) for z in "NSVFQ"}
        o["subjects_ge_20V"] = sum(sum(L["V"][r]["S2"]["ref_V"] for r in v) >= 20 for v in U.values())
        out["V"] = o
    if pick != "S2":
        X = {}
        ok = lambda v, f: f(v) if isinstance(v, float) else False  # not measurable never passes
        if "V" in out:
            X["X1"] = (out["V"]["unavailable_NSV"][pick]["hi"], 0.01, "<="); X["X2"] = (out["V"]["V_recall"]["diff"]["lo"], -0.01, ">=")
        if "Q" in out:
            X["X3"] = (out["Q"]["class1+2"]["invalid_s"][pick]["hi"], 0.05, "<="); X["X5"] = (out["Q"]["class3"]["V_shown"]["diff"]["hi"], 0.0, "<")
        if "C" in out:
            X["X4"] = (out["C"]["N+A+O"]["invalid_s"][pick]["hi"], 0.03, "<=")
        cmp = {"<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b}
        out["conditions"] = {k: {"value": v, "limit": f"{c} {l}", "pass": ok(v, lambda a: cmp[c](a, l))} for k, (v, l, c) in sorted(X.items())}
        out["ship"] = len(X) == 5 and all(v["pass"] for v in out["conditions"].values())
        half = lambda b: b[pick]["est"] <= 0.5 * b["S2"]["est"]
        out["targets"] = {"class3_time_invalid_lo_ge_0.50": ok(out["Q"]["class3"]["invalid_s"][pick]["lo"], lambda a: a >= 0.5), "class3_confN_halved": half(out["Q"]["class3"]["conf_N"]), "cinc_noisy_V_halved": half(out["C"]["noisy"]["V_shown"])}
    Path("results/r8/final_l8.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("pick", "conditions", "targets", "ship") if k in out}, indent=1)); assert NOT_MEASURABLE


if __name__ == "__main__":
    {"manifest": manifest, "detector": detector_check, "run": lambda: run(sys.argv[2]), "report": report}[sys.argv[1]]()
