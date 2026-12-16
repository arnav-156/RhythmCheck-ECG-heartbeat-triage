"""Independent checks of the round-2 protocol and of the deployed artefact (auditor tests).

They test claims made in README / DECISION_LOG, not implementation details.
"""
import json
import time
from pathlib import Path

import numpy as np
import pytest

from rhythmcheck import data, features as F, model as M
from rhythmcheck.io import load_csv
from rhythmcheck.pipeline import Predictor, analyze

ROOT = Path(__file__).parent.parent
CFG = json.loads((ROOT / "models" / "predictor.json").read_text())
CV = ROOT / "results" / "cv_r2.json"
# the round-2 selection is checked on the archived round-2 model once round 3 is deployed
_R2 = ROOT / "models" / "round2" / "predictor.json"
R2CFG = json.loads(_R2.read_text()) if _R2.exists() else CFG


def test_deployed_model_never_saw_benchmark_patients():
    recs = set(CFG["meta"]["records"])
    assert recs == set(data.DS1) | {r for r in recs if 800 <= r <= 894}  # DS1 + svdb ids only
    assert len(recs) == 100
    assert not recs & set(data.DS2)                   # historical holdout
    assert not {r for r in recs if r >= 1000}          # INCART ids are 1001-1075


def test_deployed_configs_are_the_ones_the_frozen_rule_selects():
    if not CV.exists():
        pytest.skip("no cv_r2.json")
    r = json.loads(CV.read_text())
    ok = lambda v: (v["ds1_V_se"][0] >= .85 and v["ds1_S_ppv"][0] >= .2 and v["svdb_S_ppv"][0] >= .2
                    and v["ece_temp"][0] <= .05)
    el = {k: v for k, v in r.items() if ok(v)}
    best = max(v["score"][0] for v in el.values())
    tie = {k: v for k, v in el.items() if best - v["score"][0] <= 0.01}
    pick = max(tie, key=lambda k: tie[k]["highS_S_se"][0])
    assert pick == "E_" + "+".join(R2CFG["meta"]["configs"])


def test_deployed_settings_match_validated_configs():
    from scripts.experiments_r2 import CONFIGS
    lg, cn = (CONFIGS[c] for c in R2CFG["meta"]["configs"])
    assert R2CFG["feature_set"] == lg[1] and R2CFG["cnn_side"] == cn[1] and R2CFG["use_af"]
    assert 0 < R2CFG["tau"] < 1 and 0.3 < R2CFG["T"] < 3


def test_serving_rhythm_features_equal_training_recomputation():
    """Training caches recompute rhythm features from rr_pre; serving gets them from extract()."""
    sig, fs, _ = load_csv((ROOT / "demo" / "mitdb_232.csv").read_bytes())
    from rhythmcheck import dsp
    s = dsp.preprocess(sig, fs)
    _, f = F.extract(s, dsp.detect_beats(s))
    n = len(F.RHYTHM_NAMES)
    assert np.allclose(f[:, -n:], F.rhythm_features(f[:, 0]), atol=1e-6)


def test_af_model_inputs_are_scale_free():
    """v1 learnt 'fast = AF'; the deployed inputs must not change when the heart rate doubles."""
    # RR on a 1/180 s grid, so both pre and pre/2 are whole 360 Hz samples (no quantisation effect)
    pre = np.round((np.abs(np.random.default_rng(0).normal(0.8, 0.15, 300)) + 0.3) * 180) / 180
    assert np.allclose(F.af_inputs(pre), F.af_inputs(pre / 2), atol=1e-5)


@pytest.fixture(scope="module")
def pred():
    return Predictor.load(ROOT / "models")


def test_threshold_is_monotone(pred):
    sig, fs, _ = load_csv((ROOT / "demo" / "mitdb_210.csv").read_bytes())
    n = []
    for tau in (0.3, 0.68, 0.95):
        pred.tau = tau
        n.append(int(analyze(sig, fs, pred).beats.needs_review.sum()))
    pred.tau = CFG["tau"]
    assert n[0] <= n[1] <= n[2]


def test_long_recording_is_fast_and_valid(pred):
    sig, fs, _ = load_csv((ROOT / "demo" / "mitdb_100.csv").read_bytes())
    long = np.tile(sig, 30)  # 30 min
    t = time.time()
    b = analyze(long, fs, pred).beats
    assert time.time() - t < 30
    p = b[[f"p_{c}" for c in data.CLASSES]].to_numpy()
    assert len(b) > 1500 and np.allclose(p.sum(1), 1, atol=1e-5) and (p >= 0).all()


def test_models_load_after_crlf_checkout(tmp_path, pred):
    """Regression: Windows git (autocrlf) rewrote af_lgbm.txt with CRLF and LightGBM's model_file=
    loader failed (byte offsets of trees). Serving must not depend on line endings."""
    import shutil
    for f in (ROOT / "models").iterdir():
        if f.is_file():
            if f.suffix == ".txt":
                (tmp_path / f.name).write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            else:
                shutil.copy(f, tmp_path / f.name)
    crlf = Predictor.load(tmp_path)
    sig, fs, _ = load_csv((ROOT / "demo" / "mitdb_233.csv").read_bytes())
    a, b = analyze(sig, fs, pred).beats, analyze(sig, fs, crlf).beats
    assert np.allclose(a[[f"p_{c}" for c in data.CLASSES]], b[[f"p_{c}" for c in data.CLASSES]])
