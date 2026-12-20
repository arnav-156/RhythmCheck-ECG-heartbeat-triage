"""Round 8: where in a recording is there no readable ECG? Label-free, unit-free, local.

The beat detector rescales its threshold to whatever signal is left, so a disconnected electrode yields "beats" that the
classifier must name. This module measures a 10-s window every 2 s and marks cells as
  0 valid        1 no signal (electrode off, dropout)        2 unreadable (severe artefact)

Amplitude alone is not enough: readable heartbeats at 5-14 % of a recording's usual QRS size exist (afdb 05091, 05121). "No
signal" therefore also needs the absence of a recurring QRS shape.

Memory: filtered in 10-min pieces; only per-cell and per-event arrays are kept.
"""
import numpy as np
from scipy import signal as ss

from .data import FS

HOP_S, WIN_S = 2, 10
VALID, NO_SIGNAL, UNREADABLE = 0, 1, 2
REASONS = {NO_SIGNAL: "no readable ECG signal here (electrode off or signal dropout)",
           UNREADABLE: "signal too disturbed to read (severe artefact)"}
CELL_NAMES = ["amp_rel", "recur", "recur_best", "agree", "contrast", "kurt", "band", "rr_bad", "rate", "floor", "big"]
_QRS = ss.butter(2, [5.0, 20.0], btype="bandpass", fs=FS, output="sos")
_PIECE, _PAD = 600, 8


def _second_detector(y):
    """Amplitude-based QRS detector (a different principle from dsp.detect_beats), on the |QRS band|."""
    a = np.convolve(y, np.ones(14) / 14, mode="same")
    blk = 2 * FS
    hi = np.array([a[i:i + blk].max() for i in range(0, len(a), blk)])
    k = min(5, len(hi))
    hi = np.array([np.median(hi[max(0, i - k // 2):i + k // 2 + 1]) for i in range(len(hi))])
    return ss.find_peaks(a, height=np.maximum(0.4 * np.repeat(hi, blk)[:len(a)], 1e-12), distance=int(0.25 * FS))[0]


def _shapes(sig, r):
    off = np.arange(-int(0.12 * FS) - 9, int(0.12 * FS) + 10, 3)
    return sig[np.clip(r[:, None] + off[None], 0, len(sig) - 1)].astype(np.float32)


def _unit(a):
    a = a - a.mean(1, keepdims=True)
    return a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-9)


def _recurrence(S, r, half_s=5.0, cap=16):
    """Per event: mean and best-two correlation of its QRS shape with the other events within +-half_s (+-25 ms alignment).
    Heartbeats repeat, including a run of identical PVCs; residue and artefact do not."""
    n, lag = len(S), 3
    if n == 0:
        return np.zeros((0, 2))
    A = _unit(S[:, lag:-lag])
    B = [_unit(S[:, lag + g:S.shape[1] - lag + g]) for g in (-3, 0, 3)]
    C = np.full((n, 2 * cap), np.nan, np.float32)
    for c, o in enumerate([*range(-cap, 0), *range(1, cap + 1)]):
        i = np.arange(max(0, -o), min(n, n - o))
        if len(i) == 0:
            continue
        i = i[np.abs(r[i + o] - r[i]) <= half_s * FS]
        if len(i):
            C[i, c] = np.max([np.einsum("ij,ij->i", A[i], b[i + o]) for b in B], 0)
    has = np.isfinite(C).any(1)
    med, best = np.zeros(n), np.zeros(n)
    med[has] = np.nanmedian(C[has], 1)
    best[has] = np.sort(np.where(np.isfinite(C[has]), C[has], -1), 1)[:, -2:].mean(1)
    return np.column_stack([med, best])


def cell_features(sig, r):
    """sig: preprocessed 360-Hz signal, r: detections -> (cell centre samples, [cells, len(CELL_NAMES)]). amp_rel is
    still absolute in column 0; `relative` turns it into a ratio to the recording's own heartbeat size."""
    r, n = np.asarray(r, np.int64), len(sig)
    hop, half = HOP_S * FS, WIN_S * FS // 2
    cen = np.arange(hop // 2, max(n, hop // 2 + 1), hop)
    # event-free measures per cell, and the second detector, piece by piece
    peak, med50, kurt, big, det2 = np.zeros(len(cen)), np.zeros(len(cen)), np.zeros(len(cen)), np.zeros(len(cen)), []
    step, pad = _PIECE * FS, _PAD * FS
    for a in range(0, n, step):
        b = min(n, a + step)
        lo, hi = max(0, a - pad), min(n, b + pad)
        x = np.asarray(sig[lo:hi], np.float64)
        y = np.abs(ss.sosfiltfilt(_QRS, x)) if len(x) > 30 else np.zeros(len(x))
        d = _second_detector(y) + lo if len(y) else np.zeros(0, int)
        det2.append(d[(d >= a) & (d < b)])
        for k in np.flatnonzero((cen >= a) & (cen < b)):
            i0, i1 = max(0, cen[k] - half) - lo, min(n, cen[k] + half) - lo
            w, v = y[i0:i1], x[i0:i1]
            p50, p98 = np.percentile(w, [50, 98])
            peak[k], med50[k] = p98, p50
            v = v - v.mean(); s2 = (v ** 2).mean()
            kurt[k] = (v ** 4).mean() / (s2 ** 2 + 1e-30); big[k] = np.abs(v).max()
    det2 = np.concatenate(det2) if det2 else np.zeros(0, int)
    F = np.zeros((len(cen), len(CELL_NAMES)), np.float64)
    F[:, 4], F[:, 5], F[:, 9] = peak / (med50 + 1e-12), kurt, med50 / (peak + 1e-12)
    F[:, 10] = big
    if len(r) == 0:
        F[:, 0] = peak
        return cen, F
    S = _shapes(sig, r)
    ptp = np.ptp(S, axis=1).astype(float)
    rec = _recurrence(S, r)
    X = np.abs(np.fft.rfft(S - S.mean(1, keepdims=True), 64, axis=1)) ** 2
    fr = np.fft.rfftfreq(64, 3 / FS)
    band = X[:, (fr >= 4) & (fr <= 16)].sum(1) / (X[:, fr >= 1].sum(1) + 1e-12)
    tol = int(0.1 * FS)
    def near(q, p):  # is there an element of sorted p within tol of each q
        if len(p) == 0:
            return np.zeros(len(q), bool)
        j = np.clip(np.searchsorted(p, q), 1, max(1, len(p) - 1))
        return np.minimum(np.abs(p[np.minimum(j, len(p) - 1)] - q), np.abs(p[j - 1] - q)) <= tol
    ok1, ok2 = near(r, det2), near(det2, r)
    rr = np.diff(r, prepend=r[0] - FS) / FS
    i0, i1 = np.searchsorted(r, cen - half), np.searchsorted(r, cen + half)
    j0, j1 = np.searchsorted(det2, cen - half), np.searchsorted(det2, cen + half)
    c1, c2 = np.concatenate([[0], np.cumsum(ok1)]), np.concatenate([[0], np.cumsum(~ok2)])
    for k in range(len(cen)):
        a, b = i0[k], i1[k]
        if b == a:
            F[k, 0] = 0.0
            continue
        F[k, 0] = np.median(ptp[a:b])
        F[k, 1], F[k, 2] = np.median(rec[a:b, 0]), np.median(rec[a:b, 1])
        F[k, 3] = (c1[b] - c1[a]) / max(1, (b - a) + (c2[j1[k]] - c2[j0[k]]))
        F[k, 6] = np.median(band[a:b])
        q = rr[a:b]
        F[k, 7] = np.mean((q < 0.33) | (q > 2.5))
        F[k, 8] = (b - a) / WIN_S
    return cen, F


def reference_amplitude(F):
    """Usual heartbeat size: the median over cells that look like ECG (recurring shape, two detectors agree). None if
    fewer than three cells do: then there is nothing to compare with and shape alone decides."""
    good = (F[:, 2] >= 0.95) & (F[:, 3] >= 0.8) & (F[:, 0] > 0) & (F[:, 4] >= 6)
    return float(np.median(F[good, 0])) if good.sum() >= 3 else None


def relative(F):
    ref = reference_amplitude(F)
    G = F.copy()
    if ref is None:
        G[:, 0] = 1.0  # unknown, not "normal": see decide()
        G[F[:, 0] == 0, 0] = 0.0
        G[:, 10] = 1.0
    else:
        G[:, 0] /= ref
        G[:, 10] /= ref
    return G, ref


def decide(G, has_ref, cfg, model=None):
    """Cell states from relative measurements G. cfg: limits {amp, recur, contrast} for "no signal", optional
    {u_recur, u_agree, u_contrast} (G2) or {theta} with `model` (G3) for "unreadable"."""
    amp, rec, con = G[:, 0], G[:, 1], G[:, 4]
    shapeless = (rec < cfg["recur"]) | (con < cfg["contrast"])
    none = amp <= 0  # no detection in the whole window
    dead = none | (((amp < cfg["amp"]) | (not has_ref)) & shapeless)
    out = np.where(dead, NO_SIGNAL, VALID).astype(np.int8)
    if "u_recur" in cfg:
        out[~dead & ((rec < cfg["u_recur"]) | (G[:, 3] < cfg["u_agree"]) | (con < cfg["u_contrast"]))] = UNREADABLE
    if model is not None:
        p = model.predict(G)
        out[~dead & (p >= cfg["theta"])] = UNREADABLE
        out[~dead & (p >= cfg["theta"]) & has_ref & (amp < cfg["amp"])] = NO_SIGNAL
    return out


class Gate:
    """Fitted gate: limits plus, for G3, a LightGBM text model. states() -> one state per 2-s cell."""

    def __init__(self, cfg, model=None):
        self.cfg, self.model = dict(cfg), model

    @classmethod
    def load(cls, d):
        import json
        from pathlib import Path
        d = Path(d)
        if not (d / "validity.json").exists():
            return None
        cfg, model = json.loads((d / "validity.json").read_text())["limits"], None
        if "theta" in cfg:
            import lightgbm as lgb
            model = lgb.Booster(model_str=(d / "validity_lgbm.txt").read_text(encoding="utf-8"))
        return cls(cfg, model)

    def states(self, sig, r):
        G, ref = relative(cell_features(sig, r)[1])
        return decide(G, ref is not None, self.cfg, self.model)


def at(states, samples):
    """State of the cell holding each sample."""
    return states[np.minimum(np.asarray(samples, np.int64) // (HOP_S * FS), len(states) - 1)]


def segments(states, n):
    """Contiguous invalid stretches of a signal of n samples -> [(start_s, end_s, state)]."""
    e = np.flatnonzero(np.diff(states)) + 1
    a, b = np.concatenate([[0], e]), np.concatenate([e, [len(states)]])
    return [(float(i * HOP_S), float(n / FS if j == len(states) else j * HOP_S), int(states[i])) for i, j in zip(a, b) if states[i] != VALID]
