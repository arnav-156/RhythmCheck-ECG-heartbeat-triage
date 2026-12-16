import numpy as np
import pytest

from rhythmcheck import model as M

torch = pytest.importorskip("torch")


def test_numpy_forward_matches_torch():
    rng = np.random.default_rng(0)
    wave = rng.standard_normal((64, 252)).astype(np.float32)
    side = rng.standard_normal((64, len(M.CNN_SIDE))).astype(np.float32)
    y = rng.integers(0, 5, 64)
    cnn = M.fit_cnn(wave, side, y, epochs=1)  # trains BN stats so folding is non-trivial
    ref = cnn.predict_proba(wave, side)
    got = M.NumpyCNN(M.export_cnn(cnn)).predict_proba(wave, side)
    assert np.abs(ref - got).max() < 1e-4
