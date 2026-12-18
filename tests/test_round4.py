"""Round-4 code: L4 label harmonisation, NaN filling, canonical fiducial, new feature blocks."""
import numpy as np

from rhythmcheck import data, dsp, features as F
from scripts.benchmark_r4 import fill_nan, map_beat


def test_l4_label_harmonisation():
    assert map_beat("S", "AFIB/AFL") == (0, 1, True)      # AF-conducted beat -> N (AAMI)
    assert map_beat("V", "AFIB/AFL") == (2, 2, True)      # V inside AF stays V
    assert map_beat("S", "SVTA") == (1, 1, False)         # SVT beats stay S
    assert map_beat("N", "N") == (0, 0, False)
    assert map_beat("U", "N")[0] == 4
    assert map_beat("P", "N") is None and map_beat("Start", "") is None


def test_fill_nan_short_gap_interpolated_long_gap_zeroed():
    fs = 100
    x = np.arange(1000, dtype=np.float32)
    x[100:120] = np.nan            # 0.2 s -> interpolated
    x[500:600] = np.nan            # 1.0 s -> zero
    y, bad = fill_nan(x, fs)
    assert bad.sum() == 120
    assert np.allclose(y[100:120], np.arange(100, 120))
    assert (y[500:600] == 0).all() and np.isfinite(y).all()


def _synthetic_ecg(n_beats=40, rr=0.8):
    fs = data.FS
    sig = np.zeros(int(fs * rr * (n_beats + 2)), np.float32)
    r = (np.arange(1, n_beats + 1) * rr * fs).astype(int)
    t = np.arange(-20, 21)
    for i in r:
        sig[i + t] += np.exp(-(t / 5.0) ** 2)
    return sig, r


def test_align_beats_maps_offset_annotations_to_one_fiducial():
    sig, r = _synthetic_ecg()
    a = dsp.align_beats(sig, r)
    b = dsp.align_beats(sig, r + int(0.04 * data.FS))     # same beats, annotated 40 ms late
    assert np.abs(a - b).max() <= 1
    assert np.abs(a - r).max() <= int(0.02 * data.FS)


def test_round4_feature_blocks_shapes_and_sanity():
    rng = np.random.default_rng(0)
    w = np.tile(np.sin(np.linspace(0, 6, F.WIN)), (80, 1)).astype(np.float32)
    a = F.atrial_features(w)
    assert a.shape == (80, len(F.ATR_NAMES)) and a[40, 0] > 0.9          # identical beats: organised
    noisy = rng.standard_normal((80, F.WIN)).astype(np.float32)
    assert F.atrial_features(noisy)[40, 0] < 0.5
    assert F.rec2_features(w, np.ones(80)).shape == (80, len(F.REC2_NAMES))
    rr = np.r_[np.full(100, 0.9), np.full(60, 0.45), np.full(100, 0.9)]
    e = F.episode_features(rr)
    assert e.shape == (260, len(F.EPI_NAMES))
    assert e[130, 0] < 0.6 < e[50, 0]                                   # the fast run is its own episode
