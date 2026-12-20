"""Controlled signal failures for round 8, applied to the raw signal (mV) before any processing.

Each failure replaces or distorts raw[a:b]. Electrode-off stretches carry no heartbeat by construction; for the others
the true beats are still present in the source but may be invisible."""
from functools import lru_cache

import numpy as np

# no_ecg: the heart signal is removed completely, so every detection inside is an artefact
NO_ECG = ("off_flat", "off_lsb", "off_white20", "off_white50", "off_residue", "off_hum", "off_drift", "rail")
LOW = ("low_5", "low_10", "low_15")
KEEPS_ECG = ("step", "clip", "em_0dB", "em_-6dB", "gain_fade")


@lru_cache(None)
def nst(name):
    import wfdb
    return wfdb.rdrecord(f"data/nstdb/{name}").p_signal[:, 0].astype(np.float64)  # 360 Hz, mV


def noise(name, n, fs, rng):
    from scipy.signal import resample_poly
    from fractions import Fraction
    m = int(n * 360 / fs) + 400
    x = nst(name)
    i = int(rng.integers(0, len(x) - m))
    f = Fraction(fs / 360).limit_denominator(1000)
    y = resample_poly(x[i:i + m], f.numerator, f.denominator)[:n]
    return y - y.mean()


def corrupt(raw, fs, kind, a, b, rng):
    """Copy of raw with the failure in samples a..b."""
    x, n = np.array(raw, np.float64), b - a
    t = np.arange(n) / fs
    lvl = float(np.median(x[max(0, a - int(fs)):a])) if a > 0 else float(np.median(x))
    if kind == "off_flat":
        y = np.full(n, lvl)
    elif kind == "off_lsb":
        y = lvl + 0.005 * rng.integers(-1, 2, n)
    elif kind in ("off_white20", "off_white50"):
        y = lvl + rng.normal(0, float(kind[9:]) / 1000 / 2, n)  # roughly 20 or 50 uV swing
    elif kind == "off_residue":  # attenuated electrode noise, 40 uV standard deviation
        e = noise("em", n, fs, rng); y = lvl + 0.04 * e / (e.std() + 1e-9)
    elif kind == "off_hum":
        y = lvl + 0.05 * np.sin(2 * np.pi * 50 * t) + rng.normal(0, 0.005, n)
    elif kind == "off_drift":
        y = lvl + 2 * (1 - np.exp(-t / 5)) + rng.normal(0, 0.005, n)
    elif kind == "rail":
        y = np.full(n, 5.0) + rng.normal(0, 0.001, n)
    elif kind == "step":
        s = np.zeros(n); s[rng.integers(0, n, max(1, int(n / fs / 5)))] = rng.choice([-3.0, 3.0]); y = x[a:b] + np.cumsum(s * np.resize([1, -1], n))
    elif kind == "clip":
        lo, hi = np.percentile(x[a:b], [10, 97]); y = np.clip(x[a:b], lo, hi)
    elif kind.startswith("em_"):
        s = x[a:b]; p = np.percentile(s, 99.5) - np.percentile(s, 0.5)
        e = noise("em", n, fs, rng)
        y = s + e * (p / np.sqrt(8)) / (e.std() + 1e-9) * 10 ** (-float(kind[3:-2]) / 20)
    elif kind == "gain_fade":
        y = lvl + (x[a:b] - lvl) * np.linspace(1, 0.02, n)
    elif kind.startswith("low_"):  # readable ECG at a few percent of its size (poor contact), not a failure to remove
        y = lvl + (x[a:b] - lvl) * float(kind[4:]) / 100 + rng.normal(0, 0.01, n)
    else:
        raise ValueError(kind)
    x[a:b] = y
    return x
