"""Round-7 evaluation primitives (project_memory/ROUND7_PROTOCOL.md). A rate without a valid denominator is
NOT_MEASURABLE, never 0; every end-to-end V call lands in exactly one attribution bucket."""
import numpy as np

NOT_MEASURABLE = "NOT_MEASURABLE"
V = 2
BUCKETS = ("true_V", "false_on_N", "false_on_S", "false_on_F", "false_on_Q", "false_on_extra", "excluded_label")


def rate(num, den):
    num, den = int(num), int(den)
    assert 0 <= num <= den, (num, den)
    return num / den if den else NOT_MEASURABLE


def require(value, name):
    """A frozen constraint may only be computed from a measurable metric."""
    if isinstance(value, str) or value is None or not np.isfinite(value):
        raise ValueError(f"{name} is {value}: it cannot be used in a selection rule")
    return float(value)


def attribute_v(det_label, is_v, excluded=()):
    """det_label: reference class matched to each detection, -1 = extra detection; is_v: final V call.
    excluded: reference classes whose labels are invalid in this dataset (NH 'A'); counted, never judged."""
    det_label, is_v = np.asarray(det_label), np.asarray(is_v, bool)
    ex = np.isin(det_label, list(excluded))
    out = {"excluded_label": int((is_v & ex).sum())}
    for c, n in ((2, "true_V"), (0, "false_on_N"), (1, "false_on_S"), (3, "false_on_F"), (4, "false_on_Q"), (-1, "false_on_extra")):
        out[n] = int((is_v & ~ex & (det_label == c)).sum())
    assert sum(out[b] for b in BUCKETS) == int(is_v.sum()), "a V call was lost or counted twice"
    return out


def v_summary(det_label, is_v, n_ref_v, hours, excluded=()):
    """n_ref_v counts every reference V beat, so beats the detector missed count against recall."""
    a = attribute_v(det_label, is_v, excluded)
    false = sum(a[b] for b in BUCKETS if b.startswith("false"))
    h = lambda k: k / hours if hours > 0 else NOT_MEASURABLE
    return {**a, "ref_V": int(n_ref_v), "missed_or_relabelled_V": int(n_ref_v) - a["true_V"], "hours": float(hours),
            "V_recall": rate(a["true_V"], n_ref_v), "V_precision": rate(a["true_V"], a["true_V"] + false),
            "false_V_per_h": h(false), **{f"{b}_per_h": h(a[b]) for b in BUCKETS if b.startswith("false")}}


def cluster_bootstrap(num, den, other=None, n=2000, seed=0, alpha=0.05):
    """Patient bootstrap of a pooled ratio sum(num)/sum(den) over per-patient arrays; with other=(num2, den2)
    the paired difference. Patients with den = 0 stay in the resampling but contribute nothing."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    if den.sum() == 0:
        return {"est": NOT_MEASURABLE, "lo": NOT_MEASURABLE, "hi": NOT_MEASURABLE, "patients": 0}
    W = np.random.default_rng(seed).multinomial(len(num), np.full(len(num), 1 / len(num)), size=n)
    r = lambda a, b: (W @ a) / np.where(W @ b > 0, W @ b, np.nan)
    d, est = r(num, den), num.sum() / den.sum()
    if other is not None:
        n2, d2 = np.asarray(other[0], float), np.asarray(other[1], float)
        d, est = d - r(n2, d2), est - n2.sum() / d2.sum()
    lo, hi = np.nanpercentile(d, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"est": float(est), "lo": float(lo), "hi": float(hi), "patients": int((den > 0).sum())}


def af_distance(rh):
    """rh: 1 AF/AFL, 0 not, per beat of one record. Beats since the last and to the next rhythm change (0 = the
    beat touching it; 10**6 = record edge, no change there) and the length of the current episode in beats."""
    rh = np.asarray(rh)
    ch = np.flatnonzero(np.diff(rh) != 0) + 1
    st, en = np.concatenate([[0], ch]), np.concatenate([ch, [len(rh)]])
    k = np.searchsorted(st, np.arange(len(rh)), "right") - 1
    i = np.arange(len(rh))
    return (np.where(st[k] == 0, 10**6, i - st[k]), np.where(en[k] == len(rh), 10**6, en[k] - 1 - i), (en - st)[k])
