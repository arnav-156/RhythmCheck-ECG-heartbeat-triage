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
    # Adaptive threshold: 30 % of the 98th percentile in 2 s blocks, median-smoothed.
    blk = 2 * FS
    hi = np.array([np.percentile(e[i:i + blk], 98) for i in range(0, len(e), blk)])
    hi = np.repeat(hi, blk)[: len(e)]
    hi = ss.medfilt(hi, 5) if len(hi) >= 5 else hi
    floor = 0.05 * np.median(hi[hi > 0]) if np.any(hi > 0) else 1e-12
    thr = 0.3 * np.maximum(hi, floor)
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
