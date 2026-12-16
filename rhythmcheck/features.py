"""Per-beat representation: raw waveform window + engineered RR / morphology features.

Every feature uses only the signal of the segment being analysed (no labels), so the same code
runs on training records and on uploaded segments. "Record-normalised" features compare each beat
with the segment's own median beat and median RR (label-free patient adaptation).
"""
import numpy as np
from scipy.ndimage import median_filter

from .data import FS

PRE, POST = int(0.25 * FS), int(0.45 * FS)  # window: -250 ms .. +450 ms around R (252 samples)
WIN = PRE + POST
DS = 6  # downsampling factor for the engineered morphology vector (42 points)

RR_NAMES = ["rr_pre", "rr_post", "rr_local", "rr_long", "pre_local", "post_local", "post_pre",
            "pre_long", "local_long"]
MORPH_NAMES = [f"w{i}" for i in range(WIN // DS)] + [
    "qrs_ptp", "qrs_max", "qrs_min", "qrs_energy", "qrs_width", "t_max", "t_min", "p_energy"]
REC_NAMES = ["tmpl_corr", "tmpl_dist", "tmpl_qrs_corr", "ptp_ratio", "width_ratio"]
# Local rhythm irregularity: separates an isolated premature beat (regular surroundings) from
# atrial fibrillation (everything irregular, beats labelled N). Appended last so existing
# feature indices do not move.
EXTRA_NAMES = ["rr_irreg"]
FEATURE_NAMES = RR_NAMES + MORPH_NAMES + REC_NAMES + EXTRA_NAMES


def windows(sig, r):
    pad = np.pad(sig, (PRE, POST), mode="edge")
    idx = r[:, None] + np.arange(WIN)[None, :]  # r shifted by PRE because of padding
    w = pad[idx]
    return w - np.median(w[:, :PRE // 2], axis=1, keepdims=True)  # baseline: early P-region


def rr_features(r):
    n = len(r)
    if n < 2:
        z = np.full(n, 0.8, dtype=np.float32)
        return np.stack([z, z, z, z] + [np.ones(n, np.float32)] * 5, 1)
    d = np.diff(r) / FS
    pre = np.concatenate([[d[0]], d])
    post = np.concatenate([d, [d[-1]]])
    local = median_filter(pre, size=min(21, n), mode="nearest")
    long = median_filter(pre, size=min(301, n), mode="nearest")
    f = np.stack([pre, post, local, long, pre / local, post / local, post / pre, pre / long,
                  local / long], 1)
    return np.clip(f, 0, 10).astype(np.float32)


def rr_irregularity(pre):
    """Median |successive RR difference| over +-10 beats, relative to the local median RR."""
    n = len(pre)
    if n < 3:
        return np.zeros(n, np.float32)
    d = np.abs(np.diff(pre, prepend=pre[0]))
    k = min(21, n)
    return np.clip(median_filter(d, size=k, mode="nearest") /
                   median_filter(pre, size=k, mode="nearest"), 0, 5)


def _qrs_width(qrs):
    """Samples where |slope| exceeds 30 % of its max (crude QRS duration, seconds)."""
    s = np.abs(np.diff(qrs, axis=1))
    above = s > 0.3 * s.max(axis=1, keepdims=True)
    first = above.argmax(1)
    last = s.shape[1] - 1 - above[:, ::-1].argmax(1)
    return (last - first) / FS


def extract(sig, r):
    """sig: 360 Hz band-passed signal; r: R-peak indices.

    Returns (wave [n, WIN] scaled by segment amplitude, feats [n, len(FEATURE_NAMES)]).
    """
    r = np.asarray(r, dtype=np.int64)
    w = windows(sig, r)
    q = w[:, PRE - int(0.06 * FS): PRE + int(0.08 * FS)]
    ptp = q.max(1) - q.min(1)
    scale = float(np.median(ptp)) if len(ptp) else 1.0
    scale = scale if scale > 1e-6 else 1.0
    w = (w / scale).astype(np.float32)
    q = q / scale

    t = w[:, PRE + int(0.15 * FS): PRE + int(0.40 * FS)]
    p = w[:, : PRE - int(0.06 * FS)]
    width = _qrs_width(q)
    morph = np.column_stack([
        w.reshape(len(w), WIN // DS, DS).mean(2),
        q.max(1) - q.min(1), q.max(1), q.min(1), (q ** 2).mean(1), width,
        t.max(1), t.min(1), (p ** 2).mean(1)])

    tmpl = np.median(w, axis=0) if len(w) else np.zeros(WIN, np.float32)
    tq = tmpl[PRE - int(0.06 * FS): PRE + int(0.08 * FS)]

    def corr(a, b):
        a = a - a.mean(1, keepdims=True)
        b = b - b.mean()
        return (a @ b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b) + 1e-8)

    rec = np.column_stack([
        corr(w, tmpl), np.sqrt(((w - tmpl) ** 2).mean(1)), corr(q, tq),
        (q.max(1) - q.min(1)) / (tq.max() - tq.min() + 1e-6),
        width / (np.median(width) + 1e-6)])
    rr = rr_features(r)
    feats = np.column_stack([rr, morph, rec, rr_irregularity(rr[:, 0])]).astype(np.float32)
    return w, np.nan_to_num(feats)
