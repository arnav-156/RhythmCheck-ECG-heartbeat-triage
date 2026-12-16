"""Round-3 unit tests: P-region features, rhythm-state context features, decision/display split."""
import numpy as np
import pytest

from rhythmcheck import features as F, model as M
from rhythmcheck.pipeline import Predictor


def _beats(n=60, inverted=()):
    """Synthetic beat windows: Gaussian P at -150 ms, QRS spike at R."""
    t = (np.arange(F.WIN) - F.PRE) / 360.0
    w = np.zeros((n, F.WIN), np.float32)
    for i in range(n):
        p = np.exp(-((t + 0.15) / 0.02) ** 2) * (-0.15 if i in inverted else 0.15)
        w[i] = p + np.exp(-(t / 0.01) ** 2)
    return w + np.random.default_rng(0).normal(0, 0.005, w.shape).astype(np.float32)


def test_p_features_flag_inverted_p_wave():
    f = F.p_wave_features(_beats(inverted=(10, 11)))
    corr, proj = f[:, F.P_NAMES.index("p_corr")], f[:, F.P_NAMES.index("p_proj")]
    assert corr[10] < 0 and corr[11] < 0 and np.median(corr) > 0.9
    assert proj[10] < 0 < np.median(proj)


def test_p_features_are_amplitude_invariant():
    w = _beats(inverted=(5,))
    a, b = F.p_wave_features(w), F.p_wave_features(w * 3.7)
    assert np.allclose(a, b, atol=1e-4)


def test_p_features_empty_record():
    assert F.p_wave_features(np.zeros((0, F.WIN), np.float32)).shape == (0, len(F.P_NAMES))


def test_context_marks_a_sustained_run():
    rr = np.r_[np.full(40, 0.8), np.full(30, 0.42), np.full(40, 0.8)]
    pc = np.r_[np.ones(40), np.full(30, 0.1), np.ones(40)]
    c = F.context_features(rr, rr / 0.8, np.ones(len(rr)), pc)
    run_short, run_oddp = c[:, F.CTX_NAMES.index("run_short")], c[:, F.CTX_NAMES.index("run_oddp")]
    assert run_short[50] == 30 and run_oddp[50] == 30 and run_short[10] == 0
    onset = c[40, F.CTX_NAMES.index("rr_prev_next")]
    assert onset > 1.5  # previous beats slow, next beats fast


def test_vector_display_keeps_decision_and_sums_to_one():
    rng = np.random.default_rng(1)
    p = rng.dirichlet(np.ones(M.K), size=200)

    class Stub(Predictor):
        def predict_proba(self, wave, feat):
            return p
    s = Stub(kind="lgbm", T=1.0, meta={"vector": [[0.5, 1.2, 0.8, 1.0, 1.0], [2.0, -1.0, 0.0, -2.0, -3.0]]})
    pred, shown = s.predict(None, None)
    assert np.array_equal(pred, p.argmax(1))  # decision unchanged by the display calibrator
    assert np.allclose(shown.sum(1), 1) and not np.allclose(shown, p)
    plain = Stub(kind="lgbm", T=1.0)
    pr2, sh2 = plain.predict(None, None)
    assert np.array_equal(pr2, p.argmax(1)) and np.allclose(sh2, p)


def test_numpy_gru_matches_torch():
    import pytest
    torch = pytest.importorskip("torch")
    from rhythmcheck import seq
    torch.manual_seed(0)
    gru = torch.nn.GRU(6, seq.HID, batch_first=True, bidirectional=True)
    out = torch.nn.Linear(2 * seq.HID, 5)
    x = np.random.default_rng(0).normal(size=(40, 6)).astype(np.float32)
    ns = seq.export(gru, out, np.zeros(6), np.ones(6))
    with torch.no_grad():
        ref = out(gru(torch.from_numpy(x)[None])[0])[0].numpy()
    assert np.allclose(ns.logits_seq(x), ref, atol=1e-4)
    p = ns.predict_proba(np.random.default_rng(1).normal(size=(300, 6)))
    assert p.shape == (300, 5) and np.allclose(p.sum(1), 1)


def test_ctxrr_serving_matches_training_block():
    """Serving computes the accepted context block from extract() output alone; it must equal the
    training columns (context_features with the real p_corr) because none of them read p_corr."""
    from rhythmcheck import features as F
    rng = np.random.default_rng(0)
    feat = rng.normal(1, 0.2, (300, len(F.FEATURE_NAMES))).astype(np.float32)
    full = F.context_features(feat[:, 0], feat[:, 4], feat[:, F.FEATURE_NAMES.index("tmpl_corr")], rng.random(300))
    idx = [F.CTX_NAMES.index(n) for n in F.CTXRR_NAMES]
    assert np.allclose(F.ctxrr_features(feat), full[:, idx])
    assert len(F.CTXRR_NAMES) == 9 and not any("pc_" in n or "oddp" in n for n in F.CTXRR_NAMES)


def test_deployed_round3_model_is_the_frozen_rule_pick():
    """The deployed configs pass constraints C1-C5 and beat round 2 by the frozen rule
    (project_memory/ROUND3_PROTOCOL.md), using only development results."""
    import json
    from pathlib import Path
    root = Path(__file__).parent.parent
    cfg = json.loads((root / "models" / "predictor.json").read_text())
    res = root / "results" / "cv_r3.json"
    if cfg["meta"].get("round") != 3 or not res.exists():
        pytest.skip("round-3 model or results not present")
    from scripts.experiments_r3 import CONFIGS
    lg = CONFIGS[cfg["meta"]["configs"][0]]
    assert cfg["feature_set"] == lg[1] and cfg["ctx"] == (lg[2] == ["CTXrr"]) and cfg["use_af"]
    assert len(cfg["meta"]["vector"][0]) == 5 and 0 < cfg["tau"] < 1
    r = json.loads(res.read_text())
    c = r["E3_" + "+".join(cfg["meta"]["configs"])]
    b = r["E3_R6_lgbm_allrhythmaf_pool+C2_cnn_rhythmaf_pool"]
    v = lambda d, k: d[k][0]
    assert v(c, "ds1_V_se") >= 0.917 and v(c, "svdb_V_se") >= 0.865                       # C1
    assert v(c, "ds1_S_ppv") >= 0.2 and v(c, "svdb_S_ppv") >= 0.2                         # C2
    assert v(c, "F_se") >= v(b, "F_se") - 0.02                                             # C3(a)
    f208 = r["F208_" + "+".join(cfg["meta"]["configs"])]["F_se_within208"][0]
    assert f208 >= 0.85                                                                    # C3(b)
    assert v(c, "decision_ece") <= 0.03 and max(v(c, "decision_ece_ds1"), v(c, "decision_ece_svdb")) <= 0.05  # C4
    assert v(c, "af_S_false_rate") <= 0.224                                                # C5
    d = np.array(c["per_seed_score"]) - np.array(b["per_seed_score"])
    assert d.mean() >= 0.005 and (d > 0).all()                                             # beats parent
