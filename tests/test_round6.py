"""Round-6 regression and robustness tests (Phase 7)."""
from pathlib import Path

import numpy as np
import pytest

from rhythmcheck import data, features
from rhythmcheck.io import InputError, load_csv
from rhythmcheck.pipeline import Predictor, analyze

ROOT = Path(__file__).parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "models" / "predictor.json").exists(), reason="no model")


@pytest.fixture(scope="module")
def pred():
    return Predictor.load(ROOT / "models")


@pytest.fixture(scope="module")
def sig100():
    return load_csv((ROOT / "demo" / "mitdb_100.csv").read_bytes())[:2]


def _probs_ok(b):
    p = b[[f"p_{c}" for c in data.CLASSES]].to_numpy()
    return np.isfinite(p).all() and np.allclose(p.sum(1), 1, atol=1e-5)


def test_analysis_is_deterministic(pred, sig100):
    sig, fs = sig100
    a, b = analyze(sig, fs, pred).beats, analyze(sig, fs, pred).beats
    assert a.equals(b)


def test_large_dc_offset_and_drift_do_not_change_calls(pred, sig100):
    sig, fs = sig100
    base = analyze(sig, fs, pred).beats
    t = np.arange(len(sig)) / fs
    shifted = analyze(sig + 250.0 + 0.5 * np.sin(2 * np.pi * 0.1 * t), fs, pred).beats
    assert abs(len(base) - len(shifted)) <= 2 and _probs_ok(shifted)


def test_shortest_allowed_segment_works(pred, sig100):
    sig, fs = sig100
    b = analyze(sig[: int(8 * fs)], fs, pred).beats
    assert len(b) >= 5 and _probs_ok(b)


@pytest.mark.parametrize("fs_new", [128, 1000])
def test_unexpected_sampling_rates(pred, sig100, fs_new):
    from scipy.signal import resample_poly
    sig, fs = sig100
    b = analyze(resample_poly(sig, fs_new, int(fs)), fs_new, pred).beats
    assert abs(len(b) - len(analyze(sig, fs, pred).beats)) <= 3 and _probs_ok(b)


def test_infinite_values_are_missing_data_not_a_crash():
    vals = [str(np.sin(i / 20)) for i in range(4000)]
    vals[50], vals[51] = "inf", "-inf"
    sig, _, _ = load_csv("\n".join(vals).encode(), fs=360)
    assert np.isnan(sig).sum() == 2


def test_too_much_missing_data_is_rejected():
    vals = [str(np.sin(i / 20)) if i % 10 else "nan" for i in range(4000)]  # 10 % missing
    with pytest.raises(InputError):
        load_csv("\n".join(vals).encode(), fs=360)


def test_corrupted_saturated_section_is_flagged(pred, sig100):
    sig, fs = sig100
    bad = sig.copy()
    i = int(20 * fs)
    bad[i: i + int(4 * fs)] = bad.max() * 20  # rail-saturated 4 s
    r = analyze(bad, fs, pred)
    assert _probs_ok(r.beats) and r.warnings


def test_ldp_features_regular_vs_premature():
    rr = np.full(60, 0.8)
    assert np.abs(features.ldp_features(rr)[:, 0]).max() < 1e-6
    rr[30], rr[31] = 0.5, 1.1  # premature beat + compensatory pause
    f = features.ldp_features(rr)
    assert f[30, 0] > 5 and f[30, 0] == f[:, 0].max()
    assert not features.ldp_features(rr[:6]).any()  # too short: zeros, never NaN


def test_pdev_slow_reference_same_shape_and_finite(sig100):
    sig, fs = sig100
    from rhythmcheck import dsp
    s = dsp.preprocess(sig, fs)
    w, f = features.extract(s, dsp.detect_beats(s))
    pre_local = f[:, features.FEATURE_NAMES.index("pre_local")]
    a = features.pdev_features(w, pre_local, f[:, 0], ref="regular")
    b = features.pdev_features(w, pre_local, f[:, 0], ref="slow")
    assert a.shape == b.shape and np.isfinite(b).all()
