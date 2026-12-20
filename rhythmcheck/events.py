"""Round 7, Track A: is a detector event a heartbeat at all? Label-free per-detection evidence.

The classifier answers "which class is this beat"; it has no way to say "this is not a beat". These features
describe the *event* (detector contrast, agreement with a second detector on a different principle, how often
its QRS shape recurs nearby, whether it splits a normal RR interval), not the noise level alone, so that a
real V beat inside a noisy stretch can still look like a beat.

Memory: the signal is filtered in CHUNK_S pieces with PAD_S of overlap; only per-beat arrays are kept.
"""
import numpy as np
from scipy import signal as ss
from scipy.ndimage import median_filter

from .data import FS

EVENT_NAMES = ["env_rel", "env_contrast", "env_flank", "env_n_peaks", "hf_rel", "lf_rel", "qrs_band", "kurt",
               "agree", "agree_frac", "repeat_top", "repeat_med", "rr_min", "rr_sum"]
CHUNK_S, PAD_S = 600, 8
_S5 = ss.butter(2, [5.0, 20.0], btype="bandpass", fs=FS, output="sos")
_S8 = ss.butter(2, [8.0, 25.0], btype="bandpass", fs=FS, output="sos")
_SH = ss.butter(2, [15.0, 40.0], btype="bandpass", fs=FS, output="sos")
_SL = ss.butter(2, [0.5, 4.0], btype="bandpass", fs=FS, output="sos")


def _take(x, r, off):
    return x[np.clip(r[:, None] + off[None, :], 0, len(x) - 1)]


def _second_detector(sig):
    """Amplitude-based QRS detector (8-25 Hz magnitude, local threshold): a different principle from the
    slope-envelope detector, so the two agree on QRS complexes and tend to disagree on noise (bSQI idea)."""
    a = np.abs(ss.sosfiltfilt(_S8, sig))
    a = np.convolve(a, np.ones(int(0.04 * FS)) / int(0.04 * FS), mode="same")
    blk = 2 * FS
    hi = np.array([a[i:i + blk].max() for i in range(0, len(a), blk)])
    hi = median_filter(hi, size=min(5, len(hi)), mode="nearest")
    thr = 0.4 * np.repeat(hi, blk)[: len(a)]
    return ss.find_peaks(a, height=np.maximum(thr, 1e-9), distance=int(0.25 * FS))[0]


def _chunk(sig, r):
    """Signal-based features of detections r (indices into this chunk)."""
    k = int(0.15 * FS)
    e = np.convolve(np.abs(np.gradient(ss.sosfiltfilt(_S5, sig))), np.ones(k) / k, mode="same")
    hf, lf = ss.sosfiltfilt(_SH, sig), ss.sosfiltfilt(_SL, sig)
    w10, w12 = np.arange(-int(0.10 * FS), int(0.10 * FS) + 1), np.arange(-int(0.12 * FS), int(0.12 * FS) + 1)
    pk = _take(e, r, w10).max(1) + 1e-9
    wide = np.arange(-int(1.5 * FS), int(1.5 * FS) + 1, 6)
    E = _take(e, r, wide)
    contrast = pk / (np.median(E, 1) + 1e-9)
    side = np.concatenate([np.arange(-int(0.45 * FS), -int(0.18 * FS)), np.arange(int(0.18 * FS), int(0.45 * FS))])
    flank = np.median(_take(e, r, side), 1) / pk
    near = _take(e, r, np.arange(-int(0.6 * FS), int(0.6 * FS) + 1, 4))
    up = (near[:, 1:-1] > near[:, :-2]) & (near[:, 1:-1] >= near[:, 2:]) & (near[:, 1:-1] > 0.3 * pk[:, None])
    q = _take(sig, r, w12)
    ptp = np.ptp(q, 1) + 1e-9
    hf_rel = _take(hf, r, side).std(1) / ptp
    lf_rel = _take(lf, r, np.arange(-int(1.0 * FS), int(1.0 * FS) + 1, 12)).std(1) / ptp
    X = np.abs(np.fft.rfft(q - q.mean(1, keepdims=True), 256, axis=1)) ** 2
    fr = np.fft.rfftfreq(256, 1 / FS)
    band = X[:, (fr >= 5) & (fr <= 15)].sum(1) / (X[:, (fr >= 1) & (fr <= 40)].sum(1) + 1e-12)
    L = _take(sig, r, wide)
    L = L - L.mean(1, keepdims=True)
    kurt = (L ** 4).mean(1) / ((L ** 2).mean(1) ** 2 + 1e-18)
    d2 = _second_detector(sig)
    if len(d2):
        j = np.clip(np.searchsorted(d2, r), 1, max(1, len(d2) - 1))
        near2 = np.minimum(np.abs(d2[np.minimum(j, len(d2) - 1)] - r), np.abs(d2[j - 1] - r))
        agree = (near2 <= int(0.1 * FS)).astype(float)
        # second-detector events within 5 s that no primary detection explains, relative to all events there
        jj = np.clip(np.searchsorted(r, d2), 1, max(1, len(r) - 1))
        un = np.minimum(np.abs(r[np.minimum(jj, len(r) - 1)] - d2), np.abs(r[jj - 1] - d2)) > int(0.1 * FS)
        cu, ca = np.concatenate([[0], np.cumsum(un)]), np.concatenate([[0], np.cumsum(agree)])
        h = 5 * FS
        nu = cu[np.searchsorted(d2, r + h, "right")] - cu[np.searchsorted(d2, r - h)]
        a, b = np.searchsorted(r, r - h), np.searchsorted(r, r + h, "right")
        frac = (ca[b] - ca[a]) / np.maximum(1, (b - a) + nu)
    else:
        agree = frac = np.zeros(len(r))
    shape = _take(sig, r, np.arange(-int(0.12 * FS), int(0.12 * FS) + 1, 3)).astype(np.float32)
    return np.column_stack([pk, contrast, flank, up.sum(1), hf_rel, lf_rel, band, kurt, agree, frac]), shape


def _repeat(S, half=30):
    """Correlation of each event's QRS shape with the half events on each side, allowing +-25 ms of
    misalignment: mean of the 3 best and the median. Heartbeats (also a PVC morphology) recur; noise does not."""
    n = len(S)
    lag = 3
    core = slice(lag, S.shape[1] - lag)
    nz = lambda A: (A - A.mean(1, keepdims=True)) / (np.linalg.norm(A - A.mean(1, keepdims=True), axis=1, keepdims=True) + 1e-9)
    A = nz(S[:, core])
    B = [nz(S[:, lag + g: S.shape[1] - lag + g]) for g in (-3, 0, 3)]
    best = np.full((n, 2 * half), -1.0, np.float32)
    for c, o in enumerate([*range(-half, 0), *range(1, half + 1)]):
        i = np.arange(max(0, -o), min(n, n - o))
        if len(i):
            best[i, c] = np.max([np.einsum("ij,ij->i", A[i], b[i + o]) for b in B], 0)
    top = -np.partition(-best, 2, axis=1)[:, :3]
    cnt = np.minimum(np.arange(n), half) + np.minimum(n - 1 - np.arange(n), half)
    best[best <= -1.0] = np.nan
    med = np.nanmedian(np.where(cnt[:, None] > 0, best, 0.0), axis=1) if n > 1 else np.zeros(n)
    return np.clip(top.mean(1), -1, 1), np.nan_to_num(med)


def event_features(sig, r):
    """sig: preprocessed 360 Hz signal; r: detections (sorted) -> float32 [len(r), len(EVENT_NAMES)]."""
    r = np.asarray(r, np.int64)
    n = len(r)
    if n == 0:
        return np.zeros((0, len(EVENT_NAMES)), np.float32)
    sig = np.asarray(sig)
    step, pad, parts, shapes = CHUNK_S * FS, PAD_S * FS, [], []
    for a in range(0, len(sig), step):
        b = len(sig) if a + 1.5 * step > len(sig) else a + step  # no tiny last chunk
        lo, hi = max(0, a - pad), min(len(sig), b + pad)
        i0, i1 = np.searchsorted(r, [lo, hi])
        m = (r[i0:i1] >= a) & (r[i0:i1] < b)
        if m.any():
            f, s = _chunk(np.asarray(sig[lo:hi], np.float64), r[i0:i1] - lo)
            parts.append(f[m]); shapes.append(s[m])
        if b == len(sig):
            break
    F, S = np.concatenate(parts), np.concatenate(shapes)
    k = min(15, n)
    F[:, 0] = F[:, 0] / (median_filter(F[:, 0], size=k, mode="nearest") + 1e-12)
    top, med = _repeat(S)
    d = np.diff(r) / FS if n > 1 else np.array([0.8])
    pre, post = np.concatenate([[d[0]], d])[:n], np.concatenate([d, [d[-1]]])[:n]
    loc = median_filter(pre, size=min(21, n), mode="nearest")
    out = np.column_stack([F, top, med, np.minimum(pre, post) / loc, (pre + post) / loc])
    return np.clip(np.nan_to_num(out), -50, 50).astype(np.float32)
