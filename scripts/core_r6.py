"""Round-6 C6 (EXPERIMENT_PLAN_R6.md): one noise-augmented copy of every CORE record (DS1 + svdb).

Noise: nstdb `em` (electrode motion) or `ma` (muscle) record, random channel and offset (seeded per record),
band-passed like the ECG and added to the band-passed 360 Hz signal; SNR drawn per 30-s block from
{0, 6, 12} dB relative to the clean band-passed signal variance. Labels unchanged; windows/features at the
reference positions refined on the NOISY signal (as serving would refine detections on it).
Writes data/cache/core_naug.npz (same keys as core_detfid.npz). Usage: python -m scripts.core_r6
"""
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data, dsp, features

SNRS, BLOCK_S = (0.0, 6.0, 12.0), 30


def noise_pool():
    out = []
    for k in ("em", "ma"):
        r = wfdb.rdrecord(f"data/nstdb/{k}")
        for ch in range(r.p_signal.shape[1]):
            out.append(dsp.bandpass(dsp.resample(r.p_signal[:, ch] - np.median(r.p_signal[:, ch]), r.fs)).astype(np.float64))
    return out


def add_noise(clean, pool, rng):
    n = len(clean)
    src = pool[rng.integers(len(pool))]
    start = int(rng.integers(len(src)))
    noise = np.resize(np.roll(src, -start), n)  # wrap-around tiling
    p_sig = float(np.var(clean))
    out = clean.astype(np.float64).copy()
    b = BLOCK_S * data.FS
    for a in range(0, n, b):
        seg = noise[a:a + b]
        v = float(np.var(seg)) + 1e-12
        snr = SNRS[rng.integers(len(SNRS))]
        out[a:a + b] += seg * np.sqrt(p_sig / 10 ** (snr / 10) / v)
    return out.astype(np.float32)


def main():
    pool = noise_pool()
    out = {k: [] for k in ("wave", "feat", "y", "rec", "rhythm")}
    for root, recs in ((Path("data/mitdb"), [str(r) for r in data.DS1]),
                       (Path("data/svdb"), sorted(p.stem for p in Path("data/svdb").glob("*.hea")))):
        for rec in recs:
            raw, fs, lead, samples, y, rhythm = data.load_annotated(root / rec)
            clean = dsp.preprocess(raw, fs)
            s = add_noise(clean, pool, np.random.default_rng(6000 + int(rec)))
            s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(s) - 1)
            pos = dsp.refine_peaks(s, s360)
            order_ok = bool(np.all(np.diff(pos) > 0))
            while not np.all(np.diff(pos) > 0):  # noise pulled two refined positions together:
                bad = np.flatnonzero(np.diff(pos) <= 0)  # both beats fall back to their reference sample
                pos[bad], pos[bad + 1] = s360[bad], s360[bad + 1]
            w, f = features.extract(s, pos)
            out["wave"].append(w); out["feat"].append(f); out["y"].append(y)
            out["rec"].append(np.full(len(y), int(rec))); out["rhythm"].append(rhythm)
            print(rec, len(y), "ordered" if order_ok else "fixed-order", flush=True)
    np.savez_compressed("data/cache/core_naug.npz", **{k: np.concatenate(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
