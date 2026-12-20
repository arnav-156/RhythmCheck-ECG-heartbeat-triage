"""Signal processing: resampling, filtering, R-peak detection and refinement."""
from fractions import Fraction

import numpy as np
from scipy import signal as ss

from .data import FS


def resample(sig, fs, target=FS):
    if fs == target:
        return np.asarray(sig, dtype=np.float32)
    f = Fraction(target / fs).limit_denominator(1000)
    return ss.resample_poly(sig, f.numerator, f.denominator).astype(np.float32)


_SOS = ss.butter(2, [0.5, 40.0], btype="bandpass", fs=FS, output="sos")


def bandpass(sig):
    """0.5-40 Hz zero-phase band-pass: removes baseline wander and high-frequency noise."""
    return ss.sosfiltfilt(_SOS, sig).astype(np.float32)


def preprocess(sig, fs):
    sig = np.asarray(sig, dtype=np.float64)
    sig = np.nan_to_num(sig - np.nanmedian(sig))
    return bandpass(resample(sig, fs))


def refine_peaks(sig, idx, half_win=0.05):
    """Move each index to the largest |deviation| from the local median within ±half_win s.

    Applied identically to reference annotations (training) and detector output (inference)
    so the classifier sees the same beat alignment in both cases.
    """
    w = int(half_win * FS)
    out = np.empty(len(idx), dtype=np.int64)
    n = len(sig)
    for k, i in enumerate(idx):
        a, b = max(0, i - w), min(n, i + w + 1)
        seg = sig[a:b]
        out[k] = a + int(np.argmax(np.abs(seg - np.median(seg))))
    return out


def detect_beats(sig):
    """Pan-Tompkins-style QRS detector on a 360 Hz band-passed signal; returns R indices.

    Envelope = smoothed |derivative| of the 5-20 Hz band (not squared: squaring gave large
    ventricular beats ~9x the energy of neighbouring normal beats, which then fell under the
    threshold -- 14 % of beats missed in record 228). Parameters chosen on DS1 only
    (experiments/scratch/detector_sweep.py).
    """
    if len(sig) < FS:
        return np.array([], dtype=np.int64)
    sos = ss.butter(2, [5.0, 20.0], btype="bandpass", fs=FS, output="sos")
    x = ss.sosfiltfilt(sos, sig)
    e = np.convolve(np.abs(np.gradient(x)), np.ones(int(0.15 * FS)) / int(0.15 * FS), mode="same")
    del x  # a 24-h recording peaks here: free each full-length array as soon as it is used
    # Adaptive threshold: 30 % of the 98th percentile in 2 s blocks, median-smoothed.
    blk = 2 * FS
    hi = np.array([np.percentile(e[i:i + blk], 98) for i in range(0, len(e), blk)])
    hi = np.repeat(hi, blk)[: len(e)]
    hi = ss.medfilt(hi, 5) if len(hi) >= 5 else hi
    floor = 0.05 * np.median(hi[hi > 0]) if np.any(hi > 0) else 1e-12
    thr = np.maximum(hi, floor, out=hi)
    thr *= 0.3
    peaks, _ = ss.find_peaks(e, height=thr, distance=int(0.25 * FS))
    if len(peaks) == 0:
        return peaks.astype(np.int64)
    # Search-back: if an RR gap > 1.66x the running median, look for a lower peak inside it.
    rr = np.diff(peaks)
    extra = []
    for k, d in enumerate(rr):
        med = np.median(rr[max(0, k - 8):k + 1])
        if d > 1.66 * med:
            a, b = peaks[k] + int(0.25 * FS), peaks[k + 1] - int(0.25 * FS)
            if b > a:
                p2, _ = ss.find_peaks(e[a:b], height=0.5 * thr[a:b], distance=int(0.25 * FS))
                extra.extend(a + p2)
    peaks = np.unique(refine_peaks(sig, np.sort(np.concatenate([peaks, np.asarray(extra, np.int64)]))))
    # Duplicate (< 200 ms) and T-wave (< 360 ms and < half the previous slope) rejection.
    keep = []
    for i in peaks:
        if keep and i - keep[-1] < int(0.2 * FS):
            if e[i] > e[keep[-1]]:
                keep[-1] = i
            continue
        if keep and i - keep[-1] < int(0.36 * FS) and e[i] < 0.5 * e[keep[-1]]:
            continue
        keep.append(i)
    keep = np.asarray(keep, dtype=np.int64)
    # Signal-peak-level check (as Pan-Tompkins' SPKI): drop candidates far weaker than the
    # running median QRS envelope -- P/T waves picked by search-back inside genuine pauses.
    if len(keep) >= 3:
        lvl = ss.medfilt(e[keep], min(9, len(keep) if len(keep) % 2 else len(keep) - 1))
        keep = keep[e[keep] >= 0.2 * lvl]
    return keep


_SOS_HF = ss.butter(2, [15.0, 40.0], btype="bandpass", fs=FS, output="sos")


def noise_index(sig, r, win_s=10):
    """Label-free signal-quality index per window: robust std of the 15-40 Hz band *outside*
    QRS complexes (+-80 ms), relative to the median QRS peak-to-peak amplitude. Clean ECG has
    little high-frequency energy between beats; muscle artefact and white noise have a lot.
    Returns an array with one value per win_s window."""
    if len(r) < 3:
        return np.array([np.inf])
    hf = ss.sosfiltfilt(_SOS_HF, sig)
    mask = np.ones(len(sig), bool)
    w = int(0.08 * FS)
    for i in r:
        mask[max(0, i - w): i + w] = False
    amp = np.median([np.ptp(sig[max(0, i - w): i + w]) for i in r]) + 1e-9
    n = int(win_s * FS)
    out = []
    for a in range(0, max(1, len(sig) - n + 1), n):
        seg = hf[a:a + n][mask[a:a + n]]
        out.append(1.4826 * np.median(np.abs(seg - np.median(seg))) / amp if len(seg) > FS else np.nan)
    return np.array(out)


def flat_fraction(raw, fs, min_s=1.0):
    """Fraction of the *raw* signal inside flat runs >= min_s (lead-off / dropout). Computed
    before filtering, because the band-pass turns a flat step into a decaying transient."""
    raw = np.asarray(raw, dtype=np.float64)
    n = max(1, int(0.25 * fs))
    if len(raw) < 4 * n:
        return 0.0
    lo, hi = np.nanpercentile(raw, [1, 99])
    blocks = raw[: len(raw) // n * n].reshape(-1, n)
    flat = np.ptp(blocks, axis=1) <= 0.01 * (hi - lo + 1e-12)
    k = int(round(min_s / 0.25))
    edges = np.diff(np.concatenate([[0], flat.astype(int), [0]]))
    runs = np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)
    return float(runs[runs >= k].sum() * n / len(raw))


def impulse_rate(raw, fs):
    """Isolated impulse artefacts per minute in the *raw* signal: samples that deviate from the
    mean of their two neighbours by more than the signal's 1-99 % range. On the 22 DS1 and 40
    svdb records the largest such deviation is 0.83 of the range, so clean ECG scores 0."""
    x = np.asarray(raw, dtype=np.float64)
    if len(x) < 3:
        return 0.0
    lo, hi = np.nanpercentile(x, [1, 99])
    d = np.abs(x[1:-1] - (x[:-2] + x[2:]) / 2) / (hi - lo + 1e-12)
    peak = (d > 1.0) & (d >= np.roll(d, 1)) & (d >= np.roll(d, -1))
    return float(peak.sum() / (len(x) / fs / 60))


def beat_noise(sig, r, win_s=2.5):
    """Per-beat signal-quality value (round 4, P1): noise_index of the win_s block holding each beat.
    Higher = noisier. Label-free; NaN blocks (too little non-QRS signal) count as clean."""
    if len(r) < 3:
        return np.full(len(r), np.inf)
    v = noise_index(sig, r, win_s)
    k = np.minimum(np.asarray(r) // int(win_s * FS), len(v) - 1)
    return np.nan_to_num(v[k], nan=0.0)


def qrs_envelope(sig):
    """The detector's QRS envelope: smoothed |derivative| of the 5-20 Hz band."""
    sos = ss.butter(2, [5.0, 20.0], btype="bandpass", fs=FS, output="sos")
    x = ss.sosfiltfilt(sos, sig)
    return np.convolve(np.abs(np.gradient(x)), np.ones(int(0.15 * FS)) / int(0.15 * FS), mode="same")


def align_beats(sig, idx, env=None, search=0.10):
    """Round 4 (P2): canonical beat fiducial, independent of where the index came from. Move to the
    QRS-envelope maximum within +-search s, then to the largest deviation within +-50 ms
    (refine_peaks). Applied identically to reference annotations (training) and detections (serving)."""
    idx = np.asarray(idx, dtype=np.int64)
    if len(idx) == 0:
        return idx
    e = qrs_envelope(sig) if env is None else env
    w, n = int(search * FS), len(sig)
    out = np.empty(len(idx), np.int64)
    for k, i in enumerate(idx):
        a, b = max(0, i - w), min(n, i + w + 1)
        out[k] = a + int(np.argmax(e[a:b]))
    return refine_peaks(sig, out)
