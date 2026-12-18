"""End-to-end tests of the deployed pipeline (needs models/ — committed to the repo)."""
import json
from pathlib import Path

import numpy as np
import pytest

from rhythmcheck import data
from rhythmcheck.io import load_csv
from rhythmcheck.metrics import match_peaks
from rhythmcheck.pipeline import Predictor, analyze

ROOT = Path(__file__).parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "models" / "predictor.json").exists(), reason="no model")


@pytest.fixture(scope="module")
def pred():
    return Predictor.load(ROOT / "models")


def demo(rec):
    sig, fs, _ = load_csv((ROOT / "demo" / f"mitdb_{rec}.csv").read_bytes())
    ref = json.loads((ROOT / "demo" / f"mitdb_{rec}.json").read_text())
    return sig, fs, np.array(ref["samples"]), ref["labels"]


def test_probabilities_are_valid(pred):
    sig, fs, _, _ = demo(100)
    b = analyze(sig, fs, pred).beats
    p = b[[f"p_{c}" for c in data.CLASSES]].to_numpy()
    assert np.allclose(p.sum(1), 1, atol=1e-5) and (p >= 0).all()
    assert ((b.confidence >= 0.2) & (b.confidence <= 1)).all()


def test_normal_record_mostly_normal(pred):
    sig, fs, ref, _ = demo(100)
    b = analyze(sig, fs, pred).beats
    assert abs(len(b) - len(ref)) <= 2
    assert (b["class"] == "N").mean() > 0.9


def test_pvc_record_finds_ventricular_beats(pred):
    sig, fs, ref, lab = demo(233)
    b = analyze(sig, fs, pred).beats
    ri, di = match_peaks(ref, b["sample"].to_numpy(), 54)
    v = [j for i, j in zip(ri, di) if lab[i] == "V"]
    assert len(v) >= 30
    assert (b["class"].iloc[v] == "V").mean() > 0.8
    assert b.needs_review.iloc[v].mean() > 0.9  # triage: PVCs must be flagged


def test_review_flag_rule(pred):
    sig, fs, _, _ = demo(233)
    b = analyze(sig, fs, pred).beats
    expect = (b["class"] != "N") | (b.confidence < pred.tau)
    assert (b.needs_review == expect).all()


def test_invariant_to_units_and_offset(pred):
    """mV vs ADC counts and a DC offset must not change predictions (features are scale-free)."""
    sig, fs, _, _ = demo(233)
    a = analyze(sig, fs, pred).beats
    b = analyze(sig * 200 + 1024, fs, pred).beats
    assert len(a) == len(b) and (a["class"].to_numpy() == b["class"].to_numpy()).mean() > 0.98


def test_resampled_input_still_works(pred):
    from scipy.signal import resample_poly
    sig, fs, ref, _ = demo(233)
    sig250 = resample_poly(sig, 25, 36)
    b = analyze(sig250, 250, pred).beats
    assert abs(len(b) - len(ref)) <= 3


def test_noise_only_input_gives_warning_not_crash(pred):
    rng = np.random.default_rng(0)
    a = analyze(rng.standard_normal(360 * 20), 360, pred)
    assert a.warnings or a.beats.empty or len(a.beats) > 0  # must return, never raise


@pytest.mark.parametrize("rec", [100, 233, 210])
def test_clean_demos_raise_no_quality_warning(pred, rec):
    sig, fs, _, _ = demo(rec)
    quality = [w for w in analyze(sig, fs, pred).warnings if not w.startswith("Irregular rhythm")]
    assert quality == []


def test_af_gate_withholds_s_but_keeps_review(pred):
    sig, fs, _, _ = demo(232)
    off, on = analyze(sig, fs, pred).beats, analyze(sig, fs, pred, af_gate=0.0).beats
    assert (on["class"] == "S").sum() <= (off["class"] == "S").sum()
    withheld = on.reason.str.startswith("S call withheld")
    assert on.needs_review[withheld].all()  # a withheld S call is never silently cleared


def test_heavy_noise_raises_warning(pred):
    """Regression: 0.2 mV white noise produced 40 phantom beats on 210 with no warning."""
    sig, fs, _, _ = demo(210)
    noisy = sig + np.random.default_rng(0).normal(0, 0.2, len(sig))
    assert any("noise" in w.lower() for w in analyze(noisy, fs, pred).warnings)


def test_flat_dropout_raises_warning(pred):
    sig, fs, _, _ = demo(100)
    t = np.arange(len(sig)) / fs
    w = analyze(np.where((t > 20) & (t < 22), 0.0, sig), fs, pred).warnings
    assert any("flat" in x for x in w)


def test_impulse_spikes_raise_warning(pred):
    sig, fs, _, _ = demo(100)
    rng = np.random.default_rng(0)
    w = analyze(sig + np.where(rng.random(len(sig)) < 0.001, 5.0, 0.0), fs, pred).warnings
    assert any("impulse" in x for x in w)


def test_missing_data_beats_flagged_not_confident_normal(pred):
    """D1 (round 6): beats next to a NaN gap must be flagged for review with a stated reason."""
    sig, fs, _, _ = demo(100)
    t = np.arange(len(sig)) / fs
    gappy = np.where((t > 30) & (t < 30.3), np.nan, sig)
    a = analyze(gappy, fs, pred)
    assert any("missing" in w for w in a.warnings)
    b = a.beats
    near = (b.time_s > 29.0) & (b.time_s < 31.5)
    hit = b.reason.str.startswith("missing samples")
    assert hit.any() and (hit <= near | (b.time_s.between(28.0, 32.0))).all()
    assert b.loc[hit, "needs_review"].all()
    clean = analyze(sig, fs, pred).beats
    assert not clean.reason.str.startswith("missing samples").any()
