"""Round-7 regression tests: evaluation validity (empty denominators, excluded labels), event features."""
import numpy as np
import pytest

from rhythmcheck import dsp, evalr7 as E, events
from rhythmcheck.data import FS


def test_empty_denominator_is_not_measurable_never_zero():
    assert E.rate(0, 0) == E.NOT_MEASURABLE
    assert E.rate(0, 5) == 0.0
    s = E.v_summary([0, 0, -1], [True, False, True], 0, 1.0)
    assert s["V_recall"] == E.NOT_MEASURABLE and s["V_precision"] == 0.0 and s["false_V_per_h"] == 2
    assert E.cluster_bootstrap([0, 0], [0, 0])["est"] == E.NOT_MEASURABLE
    with pytest.raises(ValueError):  # the round-6 C7 mistake: a vacuous metric inside a frozen rule
        E.require(E.rate(0, 0), "NH S ppv")


def test_excluded_labels_are_counted_but_not_judged():
    lab = np.array([1, 1, 2, -1, 0, 4, 3])
    s = E.v_summary(lab, np.ones(7, bool), 2, 0.5, excluded=(1,))
    assert s["excluded_label"] == 2 and s["false_on_S"] == 0
    assert (s["true_V"], s["false_on_extra"], s["false_on_N"], s["false_on_Q"], s["false_on_F"]) == (1, 1, 1, 1, 1)
    assert s["V_recall"] == 0.5 and s["V_precision"] == 0.2 and s["false_V_per_h"] == 8


def test_bootstrap_is_paired_and_by_patient():
    n, d = np.array([5, 1, 9]), np.array([10, 10, 10])
    assert E.cluster_bootstrap(n, d, other=(n, d))["lo"] == 0 == E.cluster_bootstrap(n, d, other=(n, d))["hi"]
    b = E.cluster_bootstrap(n, d)
    assert b["lo"] < b["est"] == 0.5 < b["hi"] and b["patients"] == 3


def test_af_distance():
    since, to, ln = E.af_distance([0, 0, 1, 1, 1, 0])
    assert since.tolist() == [10**6, 10**6, 0, 1, 2, 0] and to.tolist() == [1, 0, 2, 1, 0, 10**6] and ln.tolist() == [2, 2, 3, 3, 3, 1]


def _ecg(seconds=700, rr=0.8, seed=0):
    t = np.arange(int(seconds * FS)) / FS
    x = np.random.default_rng(seed).normal(0, 0.005, len(t))
    for b in np.arange(0.5, seconds - 0.5, rr):
        i = slice(int((b - 0.1) * FS), int((b + 0.1) * FS))
        x[i] += np.exp(-0.5 * ((t[i] - b) / 0.012) ** 2)
    return x


def test_event_features_chunking_and_noise_contrast():
    s = dsp.preprocess(_ecg(), FS)
    r = dsp.detect_beats(s)
    f = events.event_features(s, r)
    assert f.shape == (len(r), len(events.EVENT_NAMES)) and np.isfinite(f).all()
    old = events.CHUNK_S
    try:
        events.CHUNK_S = 10**6
        g = events.event_features(s, r)
    finally:
        events.CHUNK_S = old
    assert np.median(np.abs(f - g)) < 1e-3  # chunking does not change the features
    noise = dsp.preprocess(np.random.default_rng(1).normal(0, 1, 60 * FS), FS)
    rn = dsp.detect_beats(noise)
    k = events.EVENT_NAMES.index("env_contrast")
    assert np.median(events.event_features(noise, rn)[:, k]) < 0.5 * np.median(f[:, k])
    for n in (0, 1, 2, 3):
        assert events.event_features(s, r[:n]).shape == (n, len(events.EVENT_NAMES))


def test_side_features_do_not_mix_rhythms_at_a_boundary():
    from rhythmcheck import features as F
    p = np.r_[np.zeros(30), np.ones(30)]
    f = F.side_features(p, 20)
    assert f[30, 0] == 1 and f[30, 1] == 0      # first AF beat: the next side is all AF, the previous side none
    assert f[29, 0] == 1 and f[59, 0] == p[59]  # empty side at the end falls back to the beat itself
    causal = F.side_features(np.r_[p[:40], np.zeros(20)], 20)[:40, 1]
    assert np.allclose(causal, f[:40, 1])       # the past-side column ignores future beats
    assert F.side_features([], 20).shape == (0, 2)


def test_rule_bootstraps_one_row_per_patient_across_strata():
    from scripts.experiments_r7 import G, pooled
    rows = {"NH_clean|1": {"a": 1, "b": 2}, "NH_N1|1": {"a": 1, "b": 2}, "NH_clean|2": {"a": 0, "b": 4}}
    r = pooled(rows, "NH_", G("a"), G("b"))
    assert r["est"] == 0.25 and r["patients"] == 2


def test_harness_confidence_equals_the_deployed_predictor():
    """D7's first run skipped undoing the temperature and shifted every confidence (ledger R7)."""
    from pathlib import Path

    from rhythmcheck import dsp, features as F
    from rhythmcheck.io import load_csv
    from rhythmcheck.pipeline import Predictor
    from scripts.experiments_r7 import raw_proba, shown
    pred = Predictor.load("models")
    assert pred.T != 1.0  # otherwise this test could not catch the bug
    x, fs, _ = load_csv(sorted(Path("demo").glob("*.csv"))[0].read_bytes())
    sig = dsp.preprocess(x, fs)
    w, f = F.extract(sig, dsp.detect_beats(sig))
    cls, conf = shown(pred, raw_proba(pred, w, f))
    c0, p0 = pred.predict(w, f)
    assert (cls == c0).all() and np.allclose(conf, p0[np.arange(len(c0)), c0], atol=1e-6)
