"""End-to-end analysis used by the web app: signal -> beats -> calibrated class probabilities
-> triage flags. Also holds the deployable Predictor (model + temperature + review threshold)."""
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import dsp, features, model as M
from .data import CLASSES, FS


class BoosterModel:
    """Minimal predict_proba wrapper around a LightGBM booster loaded from text."""

    def __init__(self, path):
        import lightgbm as lgb
        self.booster = lgb.Booster(model_file=str(path))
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
    lgbm: object = None
    cnn: object = None
    af: object = None
    meta: dict = field(default_factory=dict)

    def inputs(self, feat):
        """Beat features (+ p_af, computed from the segment's own RR sequence) in model.X_NAMES order."""
        if not self.use_af:
            return feat
        p_af = self.af.predict(features.af_inputs(feat[:, 0])) if len(feat) else np.zeros(0)
        return np.column_stack([feat, p_af]).astype(np.float32)

    def predict_proba(self, wave, feat):
        X, ps = self.inputs(feat), []
        if self.lgbm is not None:
            ps.append(M.proba(self.lgbm, X[:, M.FEATURE_SETS[self.feature_set]]))
        if self.cnn is not None:
            cols = M.CNN_SIDE if self.cnn_side == "cnn_side" else M.FEATURE_SETS[self.cnn_side]
            ps.append(self.cnn.predict_proba(wave, X[:, cols]))
        return M.apply_temperature(np.mean(ps, 0), self.T)

    def save(self, d="models"):
        d = Path(d)
        d.mkdir(exist_ok=True)
        if self.lgbm is not None:  # native text format: portable across library versions
            booster = getattr(self.lgbm, "booster_", None) or self.lgbm.booster
            booster.save_model(str(d / "lgbm.txt"))
        if self.cnn is not None:  # numpy weights: serving needs no torch
            arrays = self.cnn.a if isinstance(self.cnn, M.NumpyCNN) else M.export_cnn(self.cnn)
            np.savez(d / "cnn.npz", **arrays)
        (d / "predictor.json").write_text(json.dumps(
            {"kind": self.kind, "feature_set": self.feature_set, "T": self.T, "tau": self.tau,
             "cnn_side": self.cnn_side, "use_af": self.use_af, "meta": self.meta}, indent=1))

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
            import lightgbm as lgb
            p.af = lgb.Booster(model_file=str(d / "af_lgbm.txt"))
        return p


NOISE_LIMIT = 0.025  # dsp.noise_index threshold, from DS1 only


@dataclass
class Analysis:
    signal: np.ndarray               # preprocessed 360 Hz signal
    beats: pd.DataFrame              # one row per detected beat
    warnings: list


def analyze(sig, fs, predictor: Predictor) -> Analysis:
    s = dsp.preprocess(sig, fs)
    r = dsp.detect_beats(s)
    warnings = []
    flat = dsp.flat_fraction(sig, fs)
    if flat > 0:
        warnings.append(f"{flat:.0%} of the recording is flat (lead-off or signal dropout); beats "
                        "there are missing.")
    spikes = dsp.impulse_rate(sig, fs)
    if spikes >= 3:
        warnings.append(f"{spikes:.0f} impulse spikes per minute (electrode pops or digital glitches); "
                        "some detected beats may be artefacts.")
    if len(r) < 5:
        return Analysis(s, pd.DataFrame(), warnings + [
            "Fewer than 5 heartbeats detected. The signal may be too noisy, too short, or not an ECG."])
    wave, feat = features.extract(s, r)
    p = predictor.predict_proba(wave, feat)
    pred = p.argmax(1)
    conf = p.max(1)
    review = (pred != 0) | (conf < predictor.tau)
    reason = np.where(pred != 0, "abnormal class predicted",
                      np.where(conf < predictor.tau, "low confidence", ""))
    df = pd.DataFrame({"beat": np.arange(1, len(r) + 1), "sample": r, "time_s": r / FS,
                       "rr_s": feat[:, 0], "class": [CLASSES[k] for k in pred],
                       "confidence": conf, "needs_review": review, "reason": reason})
    for i, c in enumerate(CLASSES):
        df[f"p_{c}"] = p[:, i]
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
