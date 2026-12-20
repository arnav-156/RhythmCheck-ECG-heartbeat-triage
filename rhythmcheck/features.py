"""Per-beat representation: raw waveform window + engineered RR / morphology features.

Every feature uses only the signal of the segment being analysed (no labels), so the same code
runs on training records and on uploaded segments. "Record-normalised" features compare each beat
with the segment's own median beat and median RR (label-free patient adaptation).
"""
import numpy as np
from scipy.ndimage import median_filter, percentile_filter, uniform_filter1d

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
# Round 2 rhythm-context features (RR only, label-free). A beat is compared with the *upper*
# quantiles of the surrounding RR distribution, not its median, so that a rhythm in which
# premature beats are the majority (median RR = premature RR) still shows them as short.
RHYTHM_NAMES = ["pre_q75", "pre_q90", "post_q75", "rr_spread", "frac_short", "irreg_wide", "rr_cv"]
FEATURE_NAMES = RR_NAMES + MORPH_NAMES + REC_NAMES + EXTRA_NAMES + RHYTHM_NAMES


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


def rhythm_features(pre):
    """pre: pre-RR intervals (s) of consecutive beats of one segment -> [n, len(RHYTHM_NAMES)]."""
    n = len(pre)
    if n < 3:
        return np.tile(np.array([1, 1, 1, 0, 0, 0, 0], np.float32), (n, 1))
    pre = np.asarray(pre, np.float64)
    post = np.concatenate([pre[1:], pre[-1:]])
    k = min(65, n)
    q10, q75, q90, med = (percentile_filter(pre, q, size=k, mode="nearest") for q in (10, 75, 90, 50))
    frac_short = uniform_filter1d((pre < 0.85 * q75).astype(float), k, mode="nearest")
    d = np.abs(np.diff(pre, prepend=pre[0]))
    kw = min(61, n)
    irreg_wide = median_filter(d, size=kw, mode="nearest") / median_filter(pre, size=kw, mode="nearest")
    m1 = uniform_filter1d(pre, min(21, n), mode="nearest")
    m2 = uniform_filter1d(pre ** 2, min(21, n), mode="nearest")
    cv = np.sqrt(np.maximum(m2 - m1 ** 2, 0)) / m1
    f = np.stack([pre / q75, pre / q90, post / q75, (q90 - q10) / med, frac_short, irreg_wide, cv], 1)
    return np.clip(np.nan_to_num(f), 0, 10).astype(np.float32)


def rr_only_features(pre):
    """Every RR-derived feature from a pre-RR sequence (s): rr ratios + rr_irreg + rhythm."""
    r = np.concatenate([[0], np.cumsum(np.round(np.asarray(pre[1:]) * FS))]).astype(np.int64)
    rr = rr_features(r) if len(pre) > 1 else rr_features(np.zeros(len(pre), np.int64))
    return np.column_stack([rr, rr_irregularity(rr[:, 0]), rhythm_features(rr[:, 0])]).astype(np.float32)


# Inputs of the RR-only AF model (models/af_lgbm.txt): scale-free irregularity only. v1 also used
# absolute RR and learnt "fast = AF" (p_af ~ 1 inside a regular SVT run, svdb 865).
AF_COLS = [4, 5, 6, 7, 8, 9, 13, 14, 15]  # RR ratios, rr_irreg, rr_spread, frac_short, irreg_wide


def af_inputs(pre):
    return rr_only_features(pre)[:, AF_COLS]


def side_features(p_af, n=20):
    """Round 7: mean p_af of the next n and of the previous n beats (self excluded) -> [len, 2]. Next to an AF
    boundary the centred p_af mixes both rhythms; one side does not. An empty side takes the beat's own value.
    The first column needs future beats (non-causal), like the centred windows already in use."""
    p = np.asarray(p_af, np.float64)
    i, c = np.arange(len(p)), np.concatenate([[0.0], np.cumsum(p)])
    lo, hi = np.maximum(i - n, 0), np.minimum(i + 1 + n, len(p))
    nx, pv = hi - i - 1, i - lo
    fwd = np.where(nx > 0, (c[hi] - c[i + 1]) / np.maximum(nx, 1), p)
    bwd = np.where(pv > 0, (c[i] - c[lo]) / np.maximum(pv, 1), p)
    return np.stack([fwd, bwd], 1).astype(np.float32)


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
    feats = np.column_stack([rr, morph, rec, rr_irregularity(rr[:, 0]),
                             rhythm_features(rr[:, 0])]).astype(np.float32)
    return w, np.nan_to_num(feats)


# Round 3 (Track A1/B1): label-free P-region features. The P region is -250 .. -60 ms before R in the
# beat window; it is compared with the record's own dominant (median) P region. An ectopic atrial
# beat keeps a normal QRS but has a different P (shape, polarity, timing); in atrial fibrillation
# the P region holds no consistent wave (Ladavich & Ghoraani 2015: P-wave absence statistics).
P_NAMES = ["p_corr", "p_dist", "p_amp_ratio", "p_proj", "p_lat", "p_kurt", "p_skew", "p_energy_ratio",
           "p_tmpl_strength"]
P_END = PRE - int(0.06 * FS)


def p_wave_features(w):
    """w: beat windows of ONE record (output of extract). Returns [n, len(P_NAMES)]."""
    n = len(w)
    if n == 0:
        return np.zeros((0, len(P_NAMES)), np.float32)
    p = w[:, :P_END].astype(np.float64)
    ramp = np.linspace(0, 1, p.shape[1])
    p = p - (p[:, :1] + (p[:, -1:] - p[:, :1]) * ramp)  # remove the straight line between the ends
    tm = np.median(p, axis=0)
    tn = np.linalg.norm(tm) + 1e-8
    pc = p - p.mean(1, keepdims=True)
    tc = tm - tm.mean()
    corr = (pc @ tc) / (np.linalg.norm(pc, axis=1) * np.linalg.norm(tc) + 1e-8)
    dist = np.linalg.norm(p - tm, axis=1) / tn
    amp = np.abs(p).max(1)
    pk = int(np.abs(tm).argmax())
    proj = (p @ tm) / tn ** 2  # 1 = like the dominant P, <0 = inverted
    lat = (np.abs(p).argmax(1) - pk) / FS
    sd = p.std(1) + 1e-8
    z = (p - p.mean(1, keepdims=True)) / sd[:, None]
    energy = (p ** 2).mean(1)
    strength = np.full(n, tn / (np.median(np.linalg.norm(p, axis=1)) + 1e-8))  # how consistent P is in this record
    f = np.column_stack([corr, dist, amp / (np.median(amp) + 1e-8), proj, lat, (z ** 4).mean(1), (z ** 3).mean(1),
                         energy / (np.median(energy) + 1e-8), strength])
    return np.nan_to_num(f).astype(np.float32)


# Round 3 (Track A2): rhythm-state context. A sustained ectopic run is not premature beat-to-beat,
# but its onset and offset are changes of state: RR and P shape differ between the beats before and
# after. Neighbour values plus "before vs after" medians plus run lengths of short-RR / odd-P beats.
CTX_NAMES = ["pl_m2", "pl_m1", "pl_p1", "pl_p2", "tc_m1", "tc_p1", "pc_m1", "pc_p1", "rr_prev_next",
             "rr_prev_long", "pc_prev25", "pc_next25", "run_short", "run_oddp"]


def _run_lengths(mask):
    """Length of the run of True values each element belongs to (0 where False)."""
    out = np.zeros(len(mask), np.float32)
    i = 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j < len(mask) and mask[j]:
                j += 1
            out[i:j] = j - i
            i = j
        else:
            i += 1
    return out


def context_features(rr_pre, pre_local, tmpl_corr, p_corr, k=25):
    """Per-record arrays (beat order) -> [n, len(CTX_NAMES)]."""
    n = len(rr_pre)
    if n == 0:
        return np.zeros((0, len(CTX_NAMES)), np.float32)

    def sh(a, s):  # value of beat i+s (edge-padded)
        idx = np.clip(np.arange(n) + s, 0, n - 1)
        return a[idx]
    pad = lambda a: np.pad(a, k, mode="edge")
    rp, pp = pad(rr_pre.astype(np.float64)), pad(p_corr.astype(np.float64))
    win = np.lib.stride_tricks.sliding_window_view
    prev_rr = np.median(win(rp, k)[:n], 1)             # beats i-k .. i-1
    next_rr = np.median(win(rp, k)[k + 1: k + 1 + n], 1)  # beats i+1 .. i+k
    long_rr = np.quantile(rr_pre, 0.75) + 1e-6  # upper quantile: robust when ectopic beats are the majority
    prev_p = np.median(win(pp, k)[:n], 1)
    next_p = np.median(win(pp, k)[k + 1: k + 1 + n], 1)
    f = np.column_stack([sh(pre_local, -2), sh(pre_local, -1), sh(pre_local, 1), sh(pre_local, 2),
                         sh(tmpl_corr, -1), sh(tmpl_corr, 1), sh(p_corr, -1), sh(p_corr, 1),
                         prev_rr / (next_rr + 1e-6), prev_rr / long_rr, prev_p, next_p,
                         np.minimum(_run_lengths(rr_pre < 0.85 * long_rr), 200), np.minimum(_run_lengths(p_corr < 0.5), 200)])
    return np.nan_to_num(f).astype(np.float32)


# Round 3 (A2b, accepted): context block without P-derived columns, computable from extract() output
CTXRR_NAMES = [n for n in CTX_NAMES if not n.startswith(("pc_", "run_oddp"))]


def ctxrr_features(feat):
    """extract() features of one segment in beat order -> [n, len(CTXRR_NAMES)]. The dropped p_corr
    columns are the only ones that read p_corr, so zeros for it change nothing here."""
    c = context_features(feat[:, 0], feat[:, 4], feat[:, FEATURE_NAMES.index("tmpl_corr")], np.zeros(len(feat)))
    return c[:, [CTX_NAMES.index(n) for n in CTXRR_NAMES]]


# Round 4 (experiment AF1): rhythm-level atrial organisation from the pre-QRS part of each window.
# In sinus rhythm (with or without isolated ectopy) consecutive atrial segments repeat (P waves);
# in AF they do not (fibrillatory activity). Medians over neighbouring beats make these rhythm-state
# features, not single-beat P features (round-3 A1, rejected).
ATR_NAMES = ["atr_org8", "atr_org32", "atr_resid8"]
ATR_LO, ATR_HI = 0, PRE - int(0.06 * FS)  # -250 .. -60 ms before R


def atrial_features(wave):
    """One segment's windows in beat order -> [n, len(ATR_NAMES)]."""
    n = len(wave)
    if n < 3:
        return np.zeros((n, len(ATR_NAMES)), np.float32)
    a = wave[:, ATR_LO:ATR_HI].astype(np.float64)
    t = np.arange(a.shape[1]) - (a.shape[1] - 1) / 2
    a = a - a.mean(1, keepdims=True)
    a = a - np.outer(a @ t / (t @ t), t)  # remove linear baseline per beat
    s = np.sqrt((a ** 2).sum(1)) + 1e-9
    z = a / s[:, None]
    c = np.empty(n)
    c[1:] = (z[1:] * z[:-1]).sum(1)  # correlation with the previous beat's atrial segment
    c[0] = c[1]
    resid = np.empty(n)
    resid[1:] = np.sqrt(((a[1:] - a[:-1]) ** 2).sum(1)) / np.sqrt(s[1:] * s[:-1])
    resid[0] = resid[1]
    f = np.column_stack([median_filter(c, 17, mode="nearest"), median_filter(c, 65, mode="nearest"),
                         median_filter(resid, 17, mode="nearest")])
    return np.nan_to_num(f).astype(np.float32)


# Round 4 (experiment V1): the record template from non-premature beats only. In V-dense segments
# (bigeminy, runs) the all-beat median template is itself V-like and hides V beats (dev: NH units with
# V template correlation 0.93-0.99). Premature beats (pre_local < 0.95) are left out of the template.
REC2_NAMES = ["t2_corr", "t2_dist", "t2_qrs_corr", "t2_ptp_ratio", "t2_width_ratio"]


def rec2_features(wave, pre_local):
    """One segment's windows (as returned by extract) and pre_local -> [n, len(REC2_NAMES)]."""
    n = len(wave)
    if n == 0:
        return np.zeros((0, len(REC2_NAMES)), np.float32)
    keep = pre_local >= 0.95
    tmpl = np.median(wave[keep] if keep.sum() >= 3 else wave, axis=0)
    lo, hi = PRE - int(0.06 * FS), PRE + int(0.08 * FS)
    q, tq = wave[:, lo:hi], tmpl[lo:hi]

    def corr(a, b):
        a = a - a.mean(1, keepdims=True)
        b = b - b.mean()
        return (a @ b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b) + 1e-8)
    width = _qrs_width(q)
    f = np.column_stack([corr(wave, tmpl), np.sqrt(((wave - tmpl) ** 2).mean(1)), corr(q, tq),
                         (q.max(1) - q.min(1)) / (tq.max() - tq.min() + 1e-6),
                         width / (_qrs_width(tq[None])[0] + 1e-6)])
    return np.nan_to_num(f).astype(np.float32)


# Round 4 (experiment S1): rhythm episodes from change points of the RR series. Sustained supraventricular
# runs start and stop abruptly; sinus rate changes are gradual. Each beat gets features of its episode.
EPI_NAMES = ["ep_rate", "ep_len", "ep_onset", "ep_offset"]


def episode_features(rr_pre, k=8, jump=np.log(1.15)):
    """One segment's rr_pre (beat order) -> [n, len(EPI_NAMES)]."""
    n = len(rr_pre)
    if n < 2 * k + 2:
        return np.zeros((n, len(EPI_NAMES)), np.float32)
    lr = np.log(np.maximum(rr_pre.astype(np.float64), 1e-3))
    win = np.lib.stride_tricks.sliding_window_view
    pad = np.pad(lr, k, mode="edge")
    before = np.median(win(pad, k)[:n], 1)              # beats i-k .. i-1
    after = np.median(win(pad, k)[k: k + n], 1)          # beats i .. i+k-1
    dj = np.abs(after - before)
    cand = np.flatnonzero((dj > jump) & (dj >= np.maximum(np.roll(dj, 1), np.roll(dj, -1))))
    bounds = []
    for c in cand:  # keep change points >= k beats apart (strongest first wins by order of position)
        if not bounds or c - bounds[-1] >= k:
            bounds.append(c)
        elif dj[c] > dj[bounds[-1]]:
            bounds[-1] = c
    edges = [0] + bounds + [n]
    q75 = np.quantile(rr_pre, 0.75) + 1e-6
    f = np.zeros((n, len(EPI_NAMES)), np.float32)
    for a, b in zip(edges[:-1], edges[1:]):
        f[a:b, 0] = np.median(rr_pre[a:b]) / q75
        f[a:b, 1] = np.log1p(b - a)
        f[a:b, 2] = dj[a] if a > 0 else 0.0
        f[a:b, 3] = dj[b] if b < n else 0.0
    return f


# Round 5 (experiment S2): P-region deviation from the record's DOMINANT SINUS P template. An ectopic atrial
# focus (also when not premature: wandering pacemaker, multifocal atrial rhythm) changes P morphology; the
# template is built only from beats with regular timing (pre_local in [0.95, 1.05]). Used together with the
# ATR block, so disorganised atrial activity (AF) is visible to the model as a separate state.
PDEV_NAMES = ["pdev_corr", "pdev_resid"]


def pdev_features(wave, pre_local, rr_pre=None, ref="regular"):
    """ref="regular" (S2, deployed): template from beats with pre_local in [0.95, 1.05].
    ref="slow" (round-6 B6): only the slowest quarter (by rr_pre) of those regular beats, so a sustained
    ectopic atrial run, which is locally regular but faster than sinus, cannot build the reference."""
    n = len(wave)
    if n == 0:
        return np.zeros((0, len(PDEV_NAMES)), np.float32)
    seg = wave[:, ATR_LO:ATR_HI].astype(np.float64)
    x = np.linspace(-1, 1, seg.shape[1])
    coef = np.polyfit(x, seg.T, 1)                       # per-beat linear detrend
    seg = seg - (coef[0][:, None] * x + coef[1][:, None])
    reg = (pre_local >= 0.95) & (pre_local <= 1.05)
    if ref == "slow" and reg.sum() >= 5:
        slow = reg & (rr_pre >= np.quantile(rr_pre[reg], 0.75))
        reg = slow if slow.sum() >= 5 else reg
    tmpl = np.median(seg[reg] if reg.sum() >= 5 else seg, axis=0)
    a = seg - seg.mean(1, keepdims=True)
    b = tmpl - tmpl.mean()
    corr = (a @ b) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b) + 1e-8)
    resid = np.linalg.norm(seg - tmpl, axis=1) / (np.linalg.norm(tmpl) + 1e-6)
    return np.nan_to_num(np.column_stack([corr, resid])).astype(np.float32)


# Round 6 (experiment A6): prematurity judged against the LOCAL RR dispersion, with ectopy filtering in the
# spirit of Petrenas et al. 2015 (8-beat window, ectopic-beat filtering). In AF a short RR is typical of its
# neighbourhood and the irregularity survives removal of short-long couplets; around an isolated PAC the
# neighbourhood is regular once the couplet is removed.
LDP_NAMES = ["ldp_z", "ldp_irr_filt", "ldp_couplets"]


def ldp_features(rr_pre, k=8):
    """One segment's rr_pre (beat order) -> [n, len(LDP_NAMES)]."""
    rr = np.asarray(rr_pre, np.float64)
    n = len(rr)
    k = min(k, (n - 3) // 2)  # short segments: the neighbourhood shrinks to what the segment holds
    if k < 2:
        return np.zeros((n, len(LDP_NAMES)), np.float32)
    win = np.lib.stride_tricks.sliding_window_view
    pad = np.pad(rr, k + 1, mode="edge")
    nb = win(pad, 2 * k + 3)[:n]                   # beats i-k-1 .. i+k+1; centre index k+1
    keep = np.ones(2 * k + 3, bool); keep[[k + 1, k + 2]] = False   # drop beat i and its follower
    neigh = nb[:, keep]
    med = np.median(neigh, 1)
    mad = np.median(np.abs(neigh - med[:, None]), 1) + 0.02 * med
    z = (med - rr) / mad
    short = rr < 0.9 * np.median(win(pad, 2 * k + 3)[:n], 1)
    couplet = short & (np.roll(rr, -1) > rr * 1.15)
    couplet[-1] = False
    bad = couplet | np.roll(couplet, 1)            # the short interval and its compensatory follower
    d = np.abs(np.diff(rr, prepend=rr[0])) / np.maximum(rr, 1e-3)
    d_ok = np.where(bad | np.roll(bad, 1), np.nan, d)
    pd_ = np.pad(d_ok, k, mode="edge")
    irr = np.nanmedian(np.where(np.isnan(win(pd_, 2 * k + 1)), np.nan, win(pd_, 2 * k + 1))[:n], 1)
    cp = np.convolve(couplet.astype(float), np.ones(2 * k + 1) / (2 * k + 1), mode="same")
    return np.nan_to_num(np.column_stack([np.clip(z, -20, 20), irr, cp])).astype(np.float32)
