"""Classifiers (logistic regression, LightGBM, hybrid 1-D CNN), temperature scaling, Predictor."""
import numpy as np
from scipy.optimize import minimize_scalar

from .features import EXTRA_NAMES, FEATURE_NAMES, MORPH_NAMES, RR_NAMES, REC_NAMES

_IDX = {n: i for i, n in enumerate(FEATURE_NAMES)}
FEATURE_SETS = {
    "rr": [_IDX[n] for n in RR_NAMES],
    "rr_morph": [_IDX[n] for n in RR_NAMES + MORPH_NAMES],
    "all": [_IDX[n] for n in RR_NAMES + MORPH_NAMES + REC_NAMES],
    # scale-free subset: RR *ratios* (no absolute RR), shape scalars, record-normalised features.
    # Hypothesis: fewer patient-specific cues -> better transfer to unseen patients.
    "invariant": [_IDX[n] for n in RR_NAMES[4:] + MORPH_NAMES[-8:] + REC_NAMES],
    "ratios_rec": [_IDX[n] for n in RR_NAMES[4:] + REC_NAMES],
    "all_irreg": [_IDX[n] for n in RR_NAMES + MORPH_NAMES + REC_NAMES + EXTRA_NAMES],
    "invariant_irreg": [_IDX[n] for n in RR_NAMES[4:] + MORPH_NAMES[-8:] + REC_NAMES + EXTRA_NAMES],
}
CNN_SIDE = [_IDX[n] for n in RR_NAMES + REC_NAMES]  # side features fed next to the waveform
K = 5


def class_weights(y, power=1.0):
    """Inverse-frequency weights ** power (power=1 'balanced', 0.5 'sqrt', 0 none)."""
    counts = np.bincount(y, minlength=K).astype(float)
    w = np.where(counts > 0, (len(y) / (K * np.maximum(counts, 1))) ** power, 0.0)
    return w


# ---------------------------------------------------------------- sklearn / lightgbm
def fit_lr(X, y, power=1.0, C=0.1):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    cw = class_weights(y, power)
    m = make_pipeline(StandardScaler(), LogisticRegression(
        C=C, max_iter=3000, class_weight={i: cw[i] for i in range(K) if cw[i] > 0}))
    return m.fit(X, y)


def fit_lgbm(X, y, power=1.0, seed=0, n_estimators=400, strong_reg=False):
    import lightgbm as lgb
    cw = class_weights(y, power)
    reg = dict(num_leaves=7, min_child_samples=400, n_estimators=200, extra_trees=True,
               reg_lambda=10.0) if strong_reg else dict(num_leaves=15, min_child_samples=50,
                                                         n_estimators=n_estimators, reg_lambda=1.0)
    m = lgb.LGBMClassifier(
        objective="multiclass", num_class=K, learning_rate=0.05, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.7, random_state=seed, verbose=-1, **reg)
    return m.fit(X, y, sample_weight=cw[y])


def proba(m, X):
    """predict_proba padded to all K classes (a fold may miss rare classes)."""
    p = m.predict_proba(X)
    out = np.zeros((len(X), K))
    out[:, m.classes_] = p
    return out


# ---------------------------------------------------------------- CNN
def _torch():
    import torch
    import torch.nn as nn
    return torch, nn


def make_cnn(n_side):
    torch, nn = _torch()

    def block(i, o, k):
        return nn.Sequential(nn.Conv1d(i, o, k, padding=k // 2), nn.BatchNorm1d(o), nn.ReLU())

    class HybridCNN(nn.Module):
        def __init__(self):
            super().__init__()
            self.conv = nn.Sequential(block(1, 16, 7), nn.MaxPool1d(2), block(16, 32, 5),
                                      nn.MaxPool1d(2), block(32, 64, 5), nn.MaxPool1d(2),
                                      block(64, 64, 3), nn.AdaptiveAvgPool1d(1))
            self.side = nn.Sequential(nn.Linear(n_side, 32), nn.ReLU())
            self.head = nn.Sequential(nn.Linear(96, 64), nn.ReLU(), nn.Dropout(0.3),
                                      nn.Linear(64, K))

        def forward(self, w, s):
            return self.head(torch.cat([self.conv(w[:, None]).squeeze(-1), self.side(s)], 1))

    return HybridCNN()


class CNNModel:
    def __init__(self, net, mu, sd):
        self.net, self.mu, self.sd = net, mu, sd

    def predict_proba(self, wave, side, batch=4096):
        torch, _ = _torch()
        self.net.eval()
        s = (side - self.mu) / self.sd
        out = []
        with torch.no_grad():
            for i in range(0, len(wave), batch):
                lo = self.net(torch.from_numpy(wave[i:i + batch]),
                              torch.from_numpy(s[i:i + batch].astype(np.float32)))
                out.append(torch.softmax(lo, 1).numpy())
        return np.concatenate(out) if out else np.zeros((0, K))


def fit_cnn(wave, side, y, power=1.0, seed=0, epochs=8, augment=True):
    torch, nn = _torch()
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    torch.set_num_threads(max(1, torch.get_num_threads()))
    mu, sd = side.mean(0), side.std(0) + 1e-6
    s_all = ((side - mu) / sd).astype(np.float32)
    net = make_cnn(side.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-3, total_steps=epochs * (len(y) // 256 + 1))
    lossf = nn.CrossEntropyLoss(weight=torch.tensor(class_weights(y, power), dtype=torch.float32))
    yt = torch.from_numpy(y)
    for _ in range(epochs):
        net.train()
        perm = rng.permutation(len(y))
        for i in range(0, len(y), 256):
            b = perm[i:i + 256]
            w = wave[b]
            if augment:  # amplitude scale, baseline offset, small shift, white noise
                w = w * rng.uniform(0.8, 1.2, (len(b), 1)) + rng.normal(0, 0.05, (len(b), 1))
                w = np.roll(w, rng.integers(-4, 5), axis=1)
                w = w + rng.normal(0, 0.03, w.shape)
            loss = lossf(net(torch.from_numpy(w.astype(np.float32)), torch.from_numpy(s_all[b])), yt[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
    return CNNModel(net, mu, sd)


# ---------------------------------------------------------------- calibration
def apply_temperature(p, T):
    lp = np.log(np.clip(p, 1e-12, 1)) / T
    lp -= lp.max(1, keepdims=True)
    e = np.exp(lp)
    return e / e.sum(1, keepdims=True)


def fit_temperature(p, y):
    """Temperature minimising NLL on held-out probabilities (preserves argmax)."""
    def nll(logT):
        q = apply_temperature(p, np.exp(logT))
        return -np.mean(np.log(np.clip(q[np.arange(len(y)), y], 1e-12, 1)))
    return float(np.exp(minimize_scalar(nll, bounds=(-3, 3), method="bounded").x))
