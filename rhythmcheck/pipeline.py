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
    lgbm: object = None
    cnn: object = None
    meta: dict = field(default_factory=dict)

    def predict_proba(self, wave, feat):
        ps = []
        if self.lgbm is not None:
            ps.append(M.proba(self.lgbm, feat[:, M.FEATURE_SETS[self.feature_set]]))
        if self.cnn is not None:
            ps.append(self.cnn.predict_proba(wave, feat[:, M.CNN_SIDE]))
        return M.apply_temperature(np.mean(ps, 0), self.T)

    def save(self, d="models"):
        d = Path(d)
        d.mkdir(exist_ok=True)
        if self.lgbm is not None:  # native text format: portable across library versions
            booster = getattr(self.lgbm, "booster_", None) or self.lgbm.booster
            booster.save_model(str(d / "lgbm.txt"))
        if self.cnn is not None:
            import torch
            torch.save({"state": self.cnn.net.state_dict(), "mu": self.cnn.mu, "sd": self.cnn.sd},
                       d / "cnn.pt")
        (d / "predictor.json").write_text(json.dumps(
            {"kind": self.kind, "feature_set": self.feature_set, "T": self.T, "tau": self.tau,
             "meta": self.meta}, indent=1))

    @classmethod
    def load(cls, d="models"):
        d = Path(d)
        cfg = json.loads((d / "predictor.json").read_text())
        p = cls(**cfg)
        if (d / "lgbm.txt").exists() and p.kind in ("lgbm", "ensemble"):
            p.lgbm = BoosterModel(d / "lgbm.txt")
        if (d / "cnn.pt").exists() and p.kind in ("cnn", "ensemble"):
            import torch
            ck = torch.load(d / "cnn.pt", weights_only=False)
            net = M.make_cnn(len(M.CNN_SIDE))
            net.load_state_dict(ck["state"])
            p.cnn = M.CNNModel(net, ck["mu"], ck["sd"])
        return p


@dataclass
class Analysis:
    signal: np.ndarray               # preprocessed 360 Hz signal
    beats: pd.DataFrame              # one row per detected beat
    warnings: list


def analyze(sig, fs, predictor: Predictor) -> Analysis:
    s = dsp.preprocess(sig, fs)
    r = dsp.detect_beats(s)
    warnings = []
    if len(r) < 5:
        return Analysis(s, pd.DataFrame(), ["Fewer than 5 heartbeats detected. The signal may be "
                                            "too noisy, too short, or not an ECG."])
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
    # Atypical beats that the model still calls normal are unexplained by arrhythmia -> likely
    # noise/artefact. (Ectopic beats are *expected* to differ from the typical beat.)
    low = ((feat[:, features.FEATURE_NAMES.index("tmpl_corr")] < 0.5) & (pred == 0)).mean()
    if low > 0.2:
        warnings.append(f"{low:.0%} of beats look very different from the typical beat in this "
                        "segment without being classified as ectopic; heavy noise or artefact is "
                        "likely. Treat results with caution.")
    return Analysis(s, df, warnings)
