"""Round-7 event tables (development data only): one row per app-detector event with its event features and
whether it matched a reference beat.

  nh, long : data/cache/r7/ev_{nh,long}.npz  feat rows aligned 1:1 with devext det_s (asserted)
  core     : data/cache/r7/ev_core.npz       DS1 + svdb, clean and with nstdb noise at fixed SNRs; every event
             keeps its true reference class (or -1 = unmatched), so V beats in noise stay labelled as beats
Usage: python -m scripts.events_r7 nh|long|core
"""
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, events, features, metrics

OUT = Path("data/cache/r7")
TOL = int(0.15 * data.FS)
SNRS = (None, 12.0, 6.0, 0.0, -6.0)  # dB; None = clean
TMPL = [features.FEATURE_NAMES.index(k) for k in ("tmpl_corr", "tmpl_qrs_corr", "ptp_ratio", "width_ratio")]


def _nh(subj):
    import wfdb
    root, out = Path("data/nhdb/wfdb_files"), []
    c = np.load(f"data/cache/devext/nh/{subj}.npz")
    strips = sorted({h.stem for h in root.glob(f"{subj}-*.hea")})
    s_all, det_s, det_strip = [], c["det_s"], c["det_strip"]
    for st in strips:
        sid = int(st.replace("-", ""))
        want = det_s[det_strip == sid]
        r = wfdb.rdrecord(str(root / st))
        sig = dsp.preprocess(r.p_signal[:, 0].astype(np.float32), r.fs)
        det = dsp.detect_beats(sig)
        assert np.array_equal(det, want), (st, len(det), len(want))
        out.append(events.event_features(sig, det)); s_all.append(np.full(len(det), sid))
    order = np.concatenate(s_all)
    assert np.array_equal(order, det_strip), "strip order differs from the cache"
    return subj, np.concatenate(out)


def _long(rec):
    raw, fs, *_ = data.load_annotated(Path("data/ltdb") / rec)
    sig = dsp.preprocess(raw, fs)
    det = dsp.detect_beats(sig)
    assert np.array_equal(det, np.load(f"data/cache/devext/long/{rec}.npz")["det_s"])
    return rec, events.event_features(sig, det)


def _core(job):
    from scripts.core_r6 import noise_pool
    root, rec = job
    raw, fs, _, samples, y, _ = data.load_annotated(Path(root) / rec)
    clean = dsp.preprocess(raw, fs)
    ref = dsp.refine_peaks(clean, np.clip((samples * data.FS / fs).round().astype(int), 0, len(clean) - 1))
    pool, rng = noise_pool(), np.random.default_rng(7000 + int(rec))
    o = {k: [] for k in ("ev", "tm", "y", "snr", "miss_y", "miss_snr")}
    for snr in SNRS:
        s = clean
        if snr is not None:
            src = pool[rng.integers(len(pool))]
            nz = np.resize(np.roll(src, -int(rng.integers(len(src)))), len(clean))
            s = (clean + nz * np.sqrt(np.var(clean) / 10 ** (snr / 10) / (np.var(nz) + 1e-12))).astype(np.float32)
        det = dsp.detect_beats(s)
        ri, di = metrics.match_peaks(ref, det, TOL)
        lab = np.full(len(det), -1); lab[di] = y[ri]
        o["ev"].append(events.event_features(s, det)); o["tm"].append(features.extract(s, det)[1][:, TMPL])
        o["y"].append(lab); o["snr"].append(np.full(len(det), 99.0 if snr is None else snr))
        m = np.ones(len(ref), bool); m[ri] = False
        o["miss_y"].append(y[m]); o["miss_snr"].append(np.full(int(m.sum()), 99.0 if snr is None else snr))
    o = {k: np.concatenate(v) for k, v in o.items()}
    o["rec"] = np.full(len(o["y"]), int(rec))
    return rec, o


def main(kind, workers=5):
    OUT.mkdir(parents=True, exist_ok=True)
    if kind == "core":
        jobs = [("data/mitdb", str(r)) for r in data.DS1] + [("data/svdb", p.stem) for p in sorted(Path("data/svdb").glob("*.hea"))]
        fn = _core
    else:
        jobs, fn = [p.stem for p in sorted(Path(f"data/cache/devext/{kind}").glob("*.npz"))], {"nh": _nh, "long": _long}[kind]
    with ProcessPoolExecutor(workers if kind != "long" else 3) as ex:
        rows = list(ex.map(fn, jobs))
    if kind == "core":
        res = {k: np.concatenate([o[k] for _, o in rows]) for k in rows[0][1]}
    else:
        res = {"ev": np.concatenate([f for _, f in rows])}
    np.savez(OUT / f"ev_{kind}.npz", **res)
    print(kind, {k: v.shape for k, v in res.items()})


if __name__ == "__main__":
    main(sys.argv[1])
