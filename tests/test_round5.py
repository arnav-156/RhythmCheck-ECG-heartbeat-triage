"""Round 5: deployed model = frozen-rule pick; served window blocks (ATR, PDEV); PDEV sanity; archive."""
import json
from pathlib import Path

import numpy as np
import pytest

from rhythmcheck import features as F
from rhythmcheck.pipeline import Predictor

ROOT = Path(__file__).parent.parent


def test_pdev_identical_beats_match_template():
    w = np.tile(np.sin(np.linspace(0, 6, F.WIN)), (40, 1)).astype(np.float32)
    f = F.pdev_features(w, np.ones(40))
    assert np.allclose(f[:, 0], 1, atol=1e-5) and np.allclose(f[:, 1], 0, atol=1e-5)


def test_pdev_flags_changed_p_region():
    rng = np.random.default_rng(0)
    base = np.sin(np.linspace(0, 6, F.WIN))
    w = np.tile(base, (40, 1)) + 0.01 * rng.standard_normal((40, F.WIN))
    w[5, F.ATR_LO:F.ATR_HI] += np.hanning(F.ATR_HI - F.ATR_LO)[::-1] * 0.8  # different P on one beat
    f = F.pdev_features(w.astype(np.float32), np.ones(40))
    assert f[5, 0] < np.delete(f[:, 0], 5).min() and f[5, 1] > np.delete(f[:, 1], 5).max()


def test_old_predictor_configs_load_without_blocks():
    for d in ("models/round2", "models/round3"):
        if (ROOT / d / "predictor.json").exists():
            p = Predictor.load(ROOT / d)
            assert p.blocks == [] and len(p.lgbm_cols()) <= 82


def test_deployed_round5_model_is_rule_pick_and_serves_blocks():
    cfg = json.loads((ROOT / "models" / "predictor.json").read_text())
    sel = ROOT / "results" / "selection_r5.json"
    if cfg["meta"].get("round") != 5 or not sel.exists():
        pytest.skip("round-5 model or selection not present")
    s = json.loads(sel.read_text())["S2_pdev"]
    assert s["accepted"] and not s["failed"]
    pred = Predictor.load(ROOT / "models")
    assert pred.blocks == ["ATR", "PDEV"]
    rng = np.random.default_rng(1)
    w = rng.standard_normal((60, F.WIN)).astype(np.float32)
    feat = np.abs(rng.standard_normal((60, len(F.FEATURE_NAMES)))).astype(np.float32)
    X = pred.inputs(feat, w)
    assert X.shape[1] == max(pred.lgbm_cols()) + 1  # block columns are the last ones served
    assert len(pred.lgbm_cols()) == pred.lgbm.booster.num_feature()
    d, p = pred.predict(w, feat)
    assert np.allclose(p.sum(1), 1, atol=1e-5)
