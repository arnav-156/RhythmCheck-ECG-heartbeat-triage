import numpy as np

from rhythmcheck import data, dsp, features, metrics


def test_split_is_patient_disjoint_and_complete():
    assert not set(data.DS1) & set(data.DS2)
    assert len(data.DS1) == 22 and len(data.DS2) == 22
    assert not (set(data.DS1) | set(data.DS2)) & set(data.PACED)


def test_aami_mapping():
    assert data.AAMI["L"] == 0 and data.AAMI["A"] == 1 and data.AAMI["E"] == 2
    assert data.AAMI["F"] == 3 and data.AAMI["Q"] == 4 and "+" not in data.AAMI


def synthetic_ecg(seconds=30, hr=72, fs=360, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * fs)) / fs
    sig = np.zeros_like(t)
    beats = np.arange(0.5, seconds - 0.5, 60 / hr)
    for b in beats:
        sig += 1.2 * np.exp(-((t - b) ** 2) / (2 * 0.012 ** 2))        # QRS
        sig += 0.25 * np.exp(-((t - b - 0.25) ** 2) / (2 * 0.04 ** 2))  # T
    return sig + 0.02 * rng.standard_normal(len(t)), (beats * fs).astype(int)


def test_detector_finds_synthetic_beats():
    sig, truth = synthetic_ecg()
    det = dsp.detect_beats(dsp.preprocess(sig, 360))
    ri, _ = metrics.match_peaks(truth, det, tol=int(0.15 * 360))
    assert len(ri) / len(truth) > 0.97 and len(det) <= len(truth) + 1


def test_resample_roundtrip_length():
    sig, _ = synthetic_ecg(seconds=10, fs=250)
    assert abs(len(dsp.resample(sig, 250)) - 3600) <= 1


def test_features_shapes_and_finite():
    sig, truth = synthetic_ecg()
    s = dsp.preprocess(sig, 360)
    w, f = features.extract(s, dsp.refine_peaks(s, truth))
    assert w.shape == (len(truth), features.WIN)
    assert f.shape == (len(truth), len(features.FEATURE_NAMES))
    assert np.isfinite(f).all() and np.isfinite(w).all()


def test_premature_beat_has_low_rr_ratio():
    r = np.arange(0, 360 * 20, 300)
    r[10] -= 100  # premature beat
    f = features.rr_features(r)
    i = features.RR_NAMES.index("pre_local")
    assert f[10, i] < 0.75 and abs(f[5, i] - 1) < 0.05


def test_metrics_per_class_and_ece():
    y = np.array([0, 0, 1, 2, 2])
    p = np.array([0, 1, 1, 2, 0])
    r = metrics.per_class(y, p)
    assert r["S"]["se"] == 1.0 and r["S"]["ppv"] == 0.5 and r["V"]["se"] == 0.5
    probs = np.eye(5)[y]
    assert metrics.ece(probs, y) == 0.0
