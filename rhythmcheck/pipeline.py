"""End-to-end analysis used by the web app: signal -> beats -> calibrated class probabilities
-> triage flags. Also holds the deployable Predictor (model + temperature + review threshold)."""
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import dsp, features, model as M, validity
from .data import CLASSES, FS


def load_booster(path):
    """Load a LightGBM text model independent of line endings. The file stores byte offsets of its
    trees, so a git checkout that converts LF -> CRLF (Windows autocrlf) breaks model_file= loading."""
    import lightgbm as lgb
    return lgb.Booster(model_str=Path(path).read_text(encoding="utf-8"))  # universal newlines


def save_booster(booster, path):
    Path(path).write_text(booster.model_to_string(), encoding="utf-8", newline="\n")


class BoosterModel:
    """Minimal predict_proba wrapper around a LightGBM booster loaded from text."""

    def __init__(self, path):
        self.booster = load_booster(path)
        self.classes_ = np.arange(M.K)

    def predict_proba(self, X):
        return self.booster.predict(X)


@dataclass
class Predictor:
    kind: str                        # "lgbm" | "cnn" | "ensemble"
    feature_set: str = "all"
    T: float = 1.0                   # temperature (fit on held-out DS1 patients)
    tau: float = 0.9                 # confidence below which a beat needs human review
    cnn_side: str = "cnn_side"       # CNN side inputs: "cnn_side" (round 1) or a FEATURE_SETS name
    use_af: bool = False             # append p_af from the RR-only rhythm model (af_lgbm.txt)
    ctx: bool = False                # round 3: append features.ctxrr_features after p_af (LightGBM only)
    blocks: list = field(default_factory=list)  # round 5: segment blocks after ctx, from the windows ("ATR", "PDEV")
    lgbm: object = None
    cnn: object = None
    af: object = None
    meta: dict = field(default_factory=dict)

    def inputs(self, feat, wave=None):
        """Beat features (+ p_af, computed from the segment's own RR sequence) in model.X_NAMES order;
        then the round-5 window blocks when `wave` (the segment's beat windows) is given."""
        if not self.use_af:
            assert not self.ctx and not self.blocks, "ctx / block columns follow p_af"
            return feat
        p_af = self.af.predict(features.af_inputs(feat[:, 0])) if len(feat) else np.zeros(0)
        cols = [feat, p_af] + ([features.ctxrr_features(feat)] if self.ctx else [])
        if wave is not None:
            for b in self.blocks:
                cols.append(features.atrial_features(wave) if b == "ATR" else
                            features.pdev_features(wave, feat[:, features.FEATURE_NAMES.index("pre_local")]))
        return np.column_stack(cols).astype(np.float32)

    def lgbm_cols(self):
        n0 = len(M.X_NAMES)
        extra = list(range(n0, n0 + len(features.CTXRR_NAMES))) if self.ctx else []
        n1 = n0 + len(extra)
        nb = sum(len(features.ATR_NAMES) if b == "ATR" else len(features.PDEV_NAMES) for b in self.blocks)
        return M.FEATURE_SETS[self.feature_set] + extra + list(range(n1, n1 + nb))

    def predict_proba(self, wave, feat):
        X, ps = self.inputs(feat, wave if self.blocks else None), []
        if self.lgbm is not None:
            ps.append(M.proba(self.lgbm, X[:, self.lgbm_cols()]))
        if self.cnn is not None:
            cols = M.CNN_SIDE if self.cnn_side == "cnn_side" else M.FEATURE_SETS[self.cnn_side]
            ps.append(self.cnn.predict_proba(wave, X[:, cols]))
        return M.apply_temperature(np.mean(ps, 0), self.T)

    def predict(self, wave, feat):
        """-> (decided class per beat, displayed per-class probabilities).

        Round 3 decouples the two: the decision is the argmax of the (class-balanced) model, the shown
        probabilities come from vector scaling fit on development patients (self.meta["vector"]),
        which corrects for class balancing. Without a vector calibrator both are the temperature-
        scaled probabilities, as in rounds 1-2."""
        p = self.predict_proba(wave, feat)
        vec = self.meta.get("vector")
        if not vec or len(p) == 0:
            return p.argmax(1), p
        raw = M.apply_temperature(p, 1.0 / self.T) if self.T != 1.0 else p  # undo T: vector was fit on raw means
        a, b = np.asarray(vec[0]), np.asarray(vec[1])
        z = np.log(np.clip(raw, 1e-12, 1)) * a + b
        z = np.exp(z - z.max(1, keepdims=True))
        return raw.argmax(1), z / z.sum(1, keepdims=True)

    def save(self, d="models"):
        d = Path(d)
        d.mkdir(exist_ok=True)
        if self.lgbm is not None:  # native text format: portable across library versions
            booster = getattr(self.lgbm, "booster_", None) or self.lgbm.booster
            save_booster(booster, d / "lgbm.txt")
        if self.cnn is not None:  # numpy weights: serving needs no torch
            arrays = self.cnn.a if isinstance(self.cnn, M.NumpyCNN) else M.export_cnn(self.cnn)
            np.savez(d / "cnn.npz", **arrays)
        (d / "predictor.json").write_text(json.dumps(
            {"kind": self.kind, "feature_set": self.feature_set, "T": self.T, "tau": self.tau,
             "cnn_side": self.cnn_side, "use_af": self.use_af, "ctx": self.ctx, "blocks": self.blocks,
             "meta": self.meta}, indent=1))

    @classmethod
    def load(cls, d="models"):
        d = Path(d)
        cfg = json.loads((d / "predictor.json").read_text())
        p = cls(**cfg)
        if (d / "lgbm.txt").exists() and p.kind in ("lgbm", "ensemble"):
            p.lgbm = BoosterModel(d / "lgbm.txt")
        if (d / "cnn.npz").exists() and p.kind in ("cnn", "ensemble"):
            p.cnn = M.NumpyCNN(dict(np.load(d / "cnn.npz")))
        if p.use_af:
            p.af = load_booster(d / "af_lgbm.txt")
        return p


NOISE_LIMIT = 0.025  # dsp.noise_index threshold, from DS1 only


@dataclass
class Analysis:
    signal: np.ndarray               # preprocessed 360 Hz signal
    beats: pd.DataFrame              # one row per detected beat
    warnings: list
    invalid: list = field(default_factory=list)  # round 8: [(start_s, end_s, validity state)] without a readable ECG


UNAVAILABLE = "U"  # shown instead of a class where the signal is not readable; never counted as N, S, V, F or Q


# Irregular-rhythm note: > 50 % of beats with p_af > 0.7. Chosen on 60-s windows of DS1 (rhythm
# labels): fires on 86 % of AF windows and 5.6 % of non-AF windows, but on 29 % of windows with
# > 20 % ectopic beats (RR irregularity cannot tell AF from frequent ectopy; N-N filtering lost
# half the AF sensitivity) -> the message names both causes.
AF_WARN, AF_WARN_FRAC = 0.7, 0.5


def analyze(sig, fs, predictor: Predictor, af_gate=None, gate=None, remove=True) -> Analysis:
    """af_gate: optional p_af threshold above which S calls are withheld (moved to N) but the beat
    stays flagged for review. Off by default: on the development patients it cut false S alarms in
    AF from 19 % to 6 % of beats but also lost ~11 % of real S beats (frequent ectopy looks
    irregular).
    gate: optional validity.Gate. Research only: every round-8 gate was rejected, so the app passes none. Beats in stretches without a readable ECG get class "U" and a reason instead
    of a heartbeat class. remove: classify the readable beats as if the others had not been detected; otherwise only
    hide the classes. Without a gate the result is exactly that of rounds 5 to 7."""
    sig = np.asarray(sig, np.float64).ravel()
    if len(sig) < fs:
        return Analysis(np.zeros(0), pd.DataFrame(), ["Empty recording, or shorter than one second."])
    warnings = []
    # Missing-data policy (round 6, defect D1): non-finite samples are linearly interpolated so the
    # filters can run, but every beat whose RR interval or analysis window touches a gap is flagged for
    # review (never shown as a confident unflagged N) and a warning states how much data was missing.
    gap = ~np.isfinite(sig)
    if gap.any():
        if gap.all():
            return Analysis(np.zeros(0), pd.DataFrame(), ["No numeric samples in the recording."])
        idx = np.arange(len(sig))
        sig = np.interp(idx, idx[~gap], sig[~gap])
        warnings.append(f"{gap.mean():.1%} of the samples are missing ({gap.sum() / fs:.1f} s); they were "
                        "interpolated, beats there may be missed, and beats next to a gap are flagged for review.")
    s = dsp.preprocess(sig, fs)
    r = dsp.detect_beats(s)
    flat = dsp.flat_fraction(sig, fs)
    if flat > 0:
        warnings.append(f"{flat:.0%} of the recording is flat (lead-off or signal dropout). Real beats "
                        "there cannot be seen, and any beat shown in or next to it may be an artefact: do not rely on "
                        "its class.")
    spikes = dsp.impulse_rate(sig, fs)
    if spikes >= 3:
        warnings.append(f"{spikes:.0f} impulse spikes per minute (electrode pops or digital glitches); "
                        "some detected beats may be artefacts.")
    if gate is not None:
        return _gated(s, fs, r, predictor, af_gate, gate, remove, warnings, gap)
    return _classify(s, fs, r, predictor, af_gate, warnings, gap)


def _gated(s, fs, r, predictor, af_gate, gate, remove, warnings, gap):
    """Classify around the stretches that have no readable ECG."""
    st = gate.states(s, r)
    inv = validity.segments(st, len(s))
    if not inv:
        return _classify(s, fs, r, predictor, af_gate, warnings, gap)
    ev = validity.at(st, r)
    bad = ev != validity.VALID
    dead_s = [sum(b - a for a, b, k in inv if k == q) for q in (validity.NO_SIGNAL, validity.UNREADABLE)]
    dur, notes = len(s) / FS, []
    if dead_s[0]:
        notes.append(f"No readable ECG in {dead_s[0] / dur:.0%} of the recording ({dead_s[0]:.0f} s): electrode off, signal "
                     "dropout or, if the electrodes were on, a long pause. No heartbeat classes are given there.")
    if dead_s[1]:
        notes.append(f"{dead_s[1] / dur:.0%} of the recording ({dead_s[1]:.0f} s) is too disturbed to read. No heartbeat classes "
                     "are given there; abnormal beats in it would be missed.")
    full = _classify(s, fs, r, predictor, af_gate, [], gap).beats if len(r) >= 5 else pd.DataFrame()
    good = r[~bad]
    if len(good) < 5:
        base, w = None, warnings + notes + ["Fewer than 5 readable heartbeats: nothing was classified."]
    else:
        a = _classify(s, fs, good, predictor, af_gate, warnings + notes, gap)
        base, w = (a.beats if remove or not bad.any() else full[~bad]), a.warnings
    if len(r) == 0:
        return Analysis(s, pd.DataFrame(), w, inv)
    df = pd.DataFrame({"beat": np.arange(1, len(r) + 1), "sample": r, "time_s": r / FS, "rr_s": np.diff(r, prepend=r[0]) / FS,
                       "class": UNAVAILABLE, "confidence": np.nan, "needs_review": True,
                       "reason": [validity.REASONS.get(int(k), "fewer than 5 readable heartbeats") for k in ev]})
    for c in (*(f"p_{c}" for c in CLASSES), "p_af"):
        df[c] = np.nan
    if base is not None:
        i = np.flatnonzero(~bad)
        for c in [c for c in base.columns if c != "beat"]:
            v = df[c].to_numpy(copy=True)
            v[i] = base[c].to_numpy()
            df[c] = v
        # an RR interval or window that crosses an unreadable stretch cannot be trusted: flag, as for missing samples
        edge = np.concatenate([[0], np.cumsum(st != validity.VALID)])
        cell = lambda t: np.clip((t // validity.HOP_S).astype(int), 0, len(st) - 1)
        t = good / FS
        lo, hi = cell(np.maximum(np.minimum(np.concatenate([[t[0]], t[:-1]]), t - 0.25), 0)), cell(t + 0.45)
        touch = i[edge[hi + 1] > edge[lo]]
        why = df["reason"].to_numpy(copy=True)
        why[touch] = [x or "next to a stretch without readable ECG" for x in why[touch]]
        df["reason"] = why
        df.loc[touch, "needs_review"] = True
    df["model_class"] = full["class"].to_numpy() if len(full) else UNAVAILABLE  # audit trail: what S2 alone would have said
    return Analysis(s, df, w, inv)


def _classify(s, fs, r, predictor, af_gate, warnings, gap) -> Analysis:
    if len(r) < 5:
        return Analysis(s, pd.DataFrame(), warnings + [
            "Fewer than 5 heartbeats detected. The signal may be too noisy, too short, or not an ECG."])
    wave, feat = features.extract(s, r)
    pred, p = predictor.predict(wave, feat)
    p_af = predictor.inputs(feat)[:, len(features.FEATURE_NAMES)] if predictor.use_af else np.zeros(len(r))
    gated = np.zeros(len(r), bool)
    if af_gate is not None and predictor.use_af:
        gated = (p_af > af_gate) & (pred == 1)
        p, pred = p.copy(), pred.copy()
        p[gated, 0] += p[gated, 1]
        p[gated, 1] = 0.0
        pred[gated] = p[gated].argmax(1)
    conf = p[np.arange(len(pred)), pred]  # shown probability of the decided class
    in_gap = np.zeros(len(r), bool)
    if gap.any():
        gt = np.flatnonzero(gap) / fs
        rt = r / FS
        lo = np.minimum(np.concatenate([[rt[0]], rt[:-1]]), rt - 0.25)  # previous beat (RR) or window start
        in_gap = np.searchsorted(gt, rt + 0.45, "right") > np.searchsorted(gt, lo, "left")
    review = (pred != 0) | (conf < predictor.tau) | gated | in_gap
    reason = np.where(in_gap, "missing samples in this beat's RR interval or window (interpolated)",
             np.where(gated, "S call withheld: irregular (AF-like) rhythm",
                      np.where(pred != 0, "abnormal class predicted",
                               np.where(conf < predictor.tau, "low confidence", ""))))
    df = pd.DataFrame({"beat": np.arange(1, len(r) + 1), "sample": r, "time_s": r / FS,
                       "rr_s": feat[:, 0], "class": [CLASSES[k] for k in pred],
                       "confidence": conf, "needs_review": review, "reason": reason})
    for i, c in enumerate(CLASSES):
        df[f"p_{c}"] = p[:, i]
    df["p_af"] = p_af
    irregular = float(np.mean(p_af > AF_WARN))
    if predictor.use_af and irregular > AF_WARN_FRAC:
        warnings.append(f"Irregular rhythm in {irregular:.0%} of beats (atrial fibrillation or very frequent "
                        "ectopic beats). Supraventricular (S) labels there are often false alarms: judge the "
                        "rhythm, not single beats.")
    hr = 60 / np.median(np.diff(r) / FS)
    if not 30 <= hr <= 220:
        warnings.append(f"Median heart rate {hr:.0f} bpm is implausible: beat detection is "
                        "probably wrong (noise, wrong sampling rate or non-ECG data).")
    # High-frequency noise between beats; 0.025 = 99.9th percentile of 10 s windows of DS1.
    ni = dsp.noise_index(s, r)
    noisy = float(np.mean(ni > NOISE_LIMIT))
    if noisy > 0.2:
        warnings.append(f"High noise (muscle artefact or interference) in {noisy:.0%} of the "
                        "recording. Expect missed or invented beats and unreliable classes there.")
    # Atypical beats that the model still calls normal are unexplained by arrhythmia -> likely
    # noise/artefact. (Ectopic beats are *expected* to differ from the typical beat.)
    low = ((feat[:, features.FEATURE_NAMES.index("tmpl_corr")] < 0.5) & (pred == 0)).mean()
    if low > 0.2:
        warnings.append(f"{low:.0%} of beats look very different from the typical beat in this "
                        "segment without being classified as ectopic; heavy noise or artefact is "
                        "likely. Treat results with caution.")
    return Analysis(s, df, warnings)
