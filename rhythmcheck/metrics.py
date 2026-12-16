"""Evaluation metrics: per-class Se/+P, confusion matrix, calibration, peak matching."""
import numpy as np

from .data import CLASSES


def confusion(y, p, k=5):
    m = np.zeros((k, k), dtype=np.int64)
    np.add.at(m, (y, p), 1)
    return m  # rows = truth, cols = prediction


def per_class(y, p, k=5):
    m = confusion(y, p, k)
    tp = np.diag(m).astype(float)
    support = m.sum(1)
    predicted = m.sum(0)
    se = np.divide(tp, support, out=np.full(k, np.nan), where=support > 0)
    ppv = np.divide(tp, predicted, out=np.full(k, np.nan), where=predicted > 0)
    f1 = np.where((se + ppv) > 0, 2 * se * ppv / (se + ppv), 0.0)
    out = {c: {"se": se[i], "ppv": ppv[i], "f1": f1[i], "support": int(support[i])}
           for i, c in enumerate(CLASSES)}
    out["macro_f1_NSV"] = float(np.nanmean(f1[:3]))
    out["accuracy"] = float(tp.sum() / max(1, m.sum()))
    out["confusion"] = m.tolist()
    return out


def ece(probs, y, n_bins=15):
    """Top-label expected calibration error."""
    conf = probs.max(1)
    correct = probs.argmax(1) == y
    bins = np.linspace(0, 1, n_bins + 1)
    e = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(e)


def reliability(probs, y, n_bins=10):
    conf = probs.max(1)
    correct = probs.argmax(1) == y
    bins = np.linspace(0, 1, n_bins + 1)
    rows = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            rows.append({"lo": lo, "hi": hi, "n": int(m.sum()),
                         "conf": float(conf[m].mean()), "acc": float(correct[m].mean())})
    return rows


def match_peaks(ref, det, tol):
    """Greedy one-to-one matching within tol samples. Returns (ref_idx, det_idx) arrays."""
    ref = np.asarray(ref)
    det = np.asarray(det)
    if len(ref) == 0 or len(det) == 0:
        return np.array([], int), np.array([], int)
    j = np.searchsorted(det, ref)
    ri, di, used = [], [], set()
    for i, (r, jj) in enumerate(zip(ref, j)):
        best, bd = None, tol + 1
        for c in (jj - 1, jj):
            if 0 <= c < len(det) and c not in used and abs(det[c] - r) < bd:
                best, bd = c, abs(det[c] - r)
        if best is not None and bd <= tol:
            used.add(best)
            ri.append(i)
            di.append(best)
    return np.array(ri, int), np.array(di, int)
