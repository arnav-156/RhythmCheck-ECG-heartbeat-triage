"""Round-7 locked benchmark L7 (project_memory/ROUND7_PROTOCOL.md section 6). Steps, each committed before the next:
  reserve  : files, checksums, patients, signal headers -> benchmarks/r7_reservation.json (no label read)
  gate     : detector validity on reference positions -> benchmarks/r7_validity.json (no model run)
  manifest : for parts that pass: label vocabulary and per-patient counts -> benchmarks/r7_manifest.json
Usage: python -m scripts.benchmark_r7 reserve|gate|manifest
"""
import hashlib
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, metrics
from scripts.download_r7 import N_PAT, SEED, selection

CPSC, NSR, IRI, B = Path("data/cpsc2020/TrainingSet.zip"), Path("data/nsrdb"), Path("data/iridia_af"), Path("benchmarks")
CPSC_RECS = [f"A{i:02d}" for i in range(1, 11)]
AAMI = {**{s: 0 for s in "NLRej"}, **{s: 1 for s in "AaJS"}, **{s: 2 for s in "VE"}, "F": 3, **{s: 4 for s in "/fQ"}}
TOL = int(0.15 * data.FS)


def nsr_recs():
    return sorted(p.stem for p in NSR.glob("*.hea"))


def records():
    return {"L7-V": CPSC_RECS, "L7-N": nsr_recs(), "L7-AF": sorted(selection())}


def signal(part, rec):
    """First channel (protocol) -> (signal, fs). CPSC 2020 amplitudes are raw units; the pipeline is scale-free."""
    if part == "L7-V":
        from scipy.io import loadmat
        with zipfile.ZipFile(CPSC) as z:
            m = loadmat(io.BytesIO(z.read(f"TrainingSet/data/{rec}.mat")))
        return np.asarray(m["ecg"], np.float32).ravel(), 400.0
    if part == "L7-N":
        import wfdb
        r = wfdb.rdrecord(str(NSR / rec), channels=[0])
        return r.p_signal[:, 0].astype(np.float32), float(r.fs)
    import h5py
    with h5py.File(IRI / "records" / f"{rec}_ecg_00.h5", "r") as f:
        x = f[next(iter(f))]
        return np.asarray(x[:, 0] if x.shape[0] > x.shape[1] else x[0], np.float32), 200.0


def labels(part, rec):
    """Frozen vocabulary. L7-V: (positions in seconds, class) of V and S labels. L7-N: every beat. L7-AF: episodes."""
    if part == "L7-V":
        from scipy.io import loadmat
        with zipfile.ZipFile(CPSC) as z:
            m = loadmat(io.BytesIO(z.read(f"TrainingSet/ref/R{rec[1:]}.mat")), struct_as_record=False, squeeze_me=True)
        m = m["ref"] if "ref" in m else m
        get = (lambda k: getattr(m, k)) if not isinstance(m, dict) else m.__getitem__
        s, v = (np.atleast_1d(np.asarray(get(k), float)).ravel() for k in ("S_ref", "V_ref"))
        s, v = s[np.isfinite(s) & (s > 0)], v[np.isfinite(v) & (v > 0)]
        t, c = np.concatenate([s, v]) / 400.0, np.concatenate([np.full(len(s), 1), np.full(len(v), 2)])
        o = np.argsort(t, kind="stable")
        return t[o], c[o]
    if part == "L7-N":
        import wfdb
        a = wfdb.rdann(str(NSR / rec), "atr")
        k = [i for i, s in enumerate(a.symbol) if s in AAMI]
        return np.asarray(a.sample, float)[k] / float(wfdb.rdheader(str(NSR / rec)).fs), np.array([AAMI[a.symbol[i]] for i in k])
    import pandas as pd
    e = pd.read_csv(IRI / "records" / f"{rec}_ecg_labels.csv")
    e = e[(e["start_file_index"] == 0)]
    stop = np.where(e["end_file_index"] == 0, e["end_qrs_index"], np.inf)  # an episode can run into the next day's file
    return e["start_qrs_index"].to_numpy(float) / 200.0, stop / 200.0


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def reserve():
    R = records()
    out = {"created": "2026-12-20", "note": "Reserved before any label was parsed. Published per-record S/V counts of CPSC 2020 were seen in a reader's documentation.",
           "iridia_rule": f"lowest record id per patient; numpy default_rng({SEED}).permutation(patients)[:{N_PAT}]; first 24-h file"}
    files = {"L7-V": [CPSC], "L7-N": [NSR / f"{r}.{e}" for r in R["L7-N"] for e in ("hea", "dat", "atr")],
             "L7-AF": [IRI / "records" / f"{r}_{e}" for r in R["L7-AF"] for e in ("ecg_00.h5", "ecg_labels.csv")]}
    for part, recs in R.items():
        hdr = {}
        for r in recs:
            x, fs = signal(part, r)
            hdr[r] = {"fs": fs, "hours": round(len(x) / fs / 3600, 3), "nan_fraction": float(np.mean(~np.isfinite(x)))}
        out[part] = {"patients": len(recs), "records": hdr, "sha256": {str(p).replace("\\", "/"): sha(p) for p in files[part]}}
        print(part, len(recs), "patients", round(sum(h["hours"] for h in hdr.values()), 1), "h", flush=True)
    (B / "r7_reservation.json").write_text(json.dumps(out, indent=1))


def _gate_one(job):
    part, rec = job
    x, fs = signal(part, rec)
    bad = ~np.isfinite(x)
    if bad.any() and not bad.all():
        i = np.arange(len(x)); x = np.interp(i, i[~bad], x[~bad])
    s = dsp.preprocess(x, fs)
    det = dsp.detect_beats(s)
    out = {"part": part, "rec": rec, "n_det": int(len(det)), "hours": len(x) / fs / 3600,
           "median_bpm": float(60 / np.median(np.diff(det) / data.FS)) if len(det) > 1 else None}
    if part == "L7-AF":
        a, b = labels(part, rec)
        out.update(episodes=int(len(a)), inside=bool(((a >= 0) & (a <= len(x) / fs)).all() and (np.minimum(b, len(x) / fs) > a).all()))
        return out
    t, c = labels(part, rec)
    ref = np.clip(np.round(t * data.FS).astype(int), 0, len(s) - 1)[c != 4]
    ri, di = metrics.match_peaks(ref, det, TOL)
    off = (det[di] - ref[ri]) / data.FS * 1000
    out.update(n_ref=int(len(ref)), n_hit=int(len(ri)), offset_median_ms=float(np.median(off)) if len(off) else None,
               offset_abs_p90_ms=float(np.percentile(np.abs(off), 90)) if len(off) else None)
    if part == "L7-N":
        ex = np.setdiff1d(np.arange(len(det)), di)
        j = np.clip(np.searchsorted(ref, det[ex]) - 1, 0, len(ref) - 1)
        after = (det[ex] - ref[j]) / data.FS
        out.update(extra=int(len(ex)), extra_t_wave_window=int(((after > 0.2) & (after < 0.45)).sum()))
    return out


def gate():
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(p, r) for p, rs in records().items() for r in rs]
    with ProcessPoolExecutor(3) as ex:  # about 1 GB per 24-h recording
        rows = list(ex.map(_gate_one, jobs))
    G = lambda p: [r for r in rows if r["part"] == p]
    ok50 = lambda r: r["offset_median_ms"] is not None and abs(r["offset_median_ms"]) <= 50
    n, v, a = G("L7-N"), G("L7-V"), G("L7-AF")
    se = lambda q: sum(r["n_hit"] for r in q) / sum(r["n_ref"] for r in q)
    v20 = [r for r in v if r["n_ref"] >= 20]
    res = {"L7-N": {"G1_pooled_Se": se(n), "G2_share_Se95": float(np.mean([r["n_hit"] / r["n_ref"] >= 0.95 for r in n])),
                    "G4_share_offset50": float(np.mean([ok50(r) for r in n])), "PPV": sum(r["n_hit"] for r in n) / sum(r["n_det"] for r in n)},
           "L7-V": {"G1v_pooled_Se_SV": se(v), "G4v_share_offset50": float(np.mean([ok50(r) for r in v20])), "patients_20_labels": len(v20), "PPV": "NOT_MEASURABLE"},
           "L7-AF": {"episode_times_inside": float(np.mean([r["inside"] for r in a])), "patients_readable": len(a),
                     "share_bpm_30_220": float(np.mean([r["median_bpm"] is not None and 30 <= r["median_bpm"] <= 220 for r in a])),
                     "patients_with_AF": sum(r["episodes"] > 0 for r in a), "Se": "NOT_MEASURABLE"}}
    p = res["L7-N"]; p["pass"] = bool(p["G1_pooled_Se"] >= 0.99 and p["G2_share_Se95"] >= 0.9 and p["G4_share_offset50"] >= 0.95)
    p = res["L7-V"]; p["pass"] = bool(p["G1v_pooled_Se_SV"] >= 0.95 and p["G4v_share_offset50"] >= 0.9)
    p = res["L7-AF"]; p["pass"] = bool(p["episode_times_inside"] == 1 and p["patients_readable"] >= 50 and p["share_bpm_30_220"] >= 0.95)
    (B / "r7_validity.json").write_text(json.dumps({"criteria": "ROUND7_PROTOCOL.md section 6", **res, "rows": rows}, indent=1))
    print(json.dumps(res, indent=1))


def manifest():
    val, out = json.loads((B / "r7_validity.json").read_text()), {}
    for part, recs in records().items():
        if not val[part]["pass"]:
            continue
        out[part] = {}
        for r in recs:
            a, c = labels(part, r)
            out[part][r] = {"AF_episodes": len(a)} if part == "L7-AF" else {"NSVFQ"[int(k)]: int(v) for k, v in Counter(c.tolist()).items()}
    (B / "r7_manifest.json").write_text(json.dumps(out, indent=1))
    print({p: dict(sum((Counter(v) for v in o.values()), Counter())) for p, o in out.items()})


if __name__ == "__main__":
    {"reserve": reserve, "gate": gate, "manifest": manifest}[sys.argv[1]]()
