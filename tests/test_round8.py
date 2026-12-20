"""Round 8: validity gate. Limits here are the G1 development limits, so the tests do not depend on what is deployed."""
from pathlib import Path

import numpy as np
import pytest

from rhythmcheck import dsp, validity as Q
from rhythmcheck.data import FS
from rhythmcheck.io import load_csv
from rhythmcheck.pipeline import UNAVAILABLE, Predictor, analyze
from scripts.corrupt_r8 import corrupt

GATE = Q.Gate({"amp": 0.461, "recur": 0.246, "contrast": 3.58})


@pytest.fixture(scope="module")
def pred():
    return Predictor.load("models")


@pytest.fixture(scope="module")
def ecg():
    """3 min at 360 Hz with ventricular beats (demo excerpt of record 208 or the first demo, repeated)."""
    p = [p for p in sorted(Path("demo").glob("*.csv")) if "208" in p.name] or sorted(Path("demo").glob("*.csv"))
    x, fs, _ = load_csv(p[0].read_bytes())
    return np.tile(x, 3), fs


def test_without_a_gate_nothing_changes(pred, ecg):
    a = analyze(*ecg, pred)
    assert a.invalid == [] and "model_class" not in a.beats and set(a.beats["class"]) <= set("NSVFQ")
    b = analyze(*ecg, pred, gate=GATE)  # clean signal: the gate must be invisible
    assert b.invalid == [] and a.beats.equals(b.beats)


@pytest.mark.parametrize("kind", ["off_flat", "off_lsb", "off_white20", "off_white50", "off_drift", "rail"])
def test_electrode_off_in_the_middle(pred, ecg, kind):
    x, fs = ecg
    y = corrupt(x, fs, kind, int(60 * fs), int(120 * fs), np.random.default_rng(0))
    s2, g = analyze(y, fs, pred), analyze(y, fs, pred, gate=GATE)
    B = g.beats
    assert len(B) == len(s2.beats)  # no event is silently deleted
    core = B[(B.time_s > 66) & (B.time_s < 114)]
    assert not core["class"].isin(list("NSVFQ")).any() and core.needs_review.all() and core.reason.str.len().gt(0).all()
    U = B[B["class"] == UNAVAILABLE]
    assert U.confidence.isna().all() and U.model_class.isin(list("NSVFQ")).all()  # audit trail kept
    assert sum(b - a for a, b, _ in g.invalid) >= 45 and any("No readable ECG" in w for w in g.warnings)
    # genuine beats well outside the dead stretch keep the classes of the intact recording
    ref = analyze(x, fs, pred).beats
    far = lambda d: d[(d.time_s < 50) | (d.time_s > 130)]
    r, b = far(ref), far(B)
    ri, di = np.searchsorted(b["sample"], r["sample"] - 5), None
    hit = np.abs(b["sample"].to_numpy()[np.minimum(ri, len(b) - 1)] - r["sample"].to_numpy()) <= 5
    same = b["class"].to_numpy()[np.minimum(ri, len(b) - 1)][hit] == r["class"].to_numpy()[hit]
    assert hit.mean() > 0.97 and same.mean() > 0.93


def test_whole_recording_dead(pred):
    for x in (np.zeros(60 * FS), np.random.default_rng(0).normal(0, 0.02, 60 * FS)):
        a = analyze(x, FS, pred, gate=GATE)
        assert not len(a.beats) or not a.beats["class"].isin(["V", "S"]).any()


def test_low_voltage_is_not_an_unplugged_electrode(pred, ecg):
    x, fs = ecg
    y = corrupt(x, fs, "low_10", int(60 * fs), int(120 * fs), np.random.default_rng(0))
    s = dsp.preprocess(y, fs)
    st = GATE.states(s, dsp.detect_beats(s))
    assert (st[31:59] > 0).mean() <= 0.1


def test_beats_next_to_a_dead_stretch_are_flagged(pred, ecg):
    x, fs = ecg
    B = analyze(corrupt(x, fs, "off_flat", int(60 * fs), int(120 * fs), np.random.default_rng(0)), fs, pred, gate=GATE).beats
    ok = np.flatnonzero(B["class"] != UNAVAILABLE)
    first_after = [i for i in ok if B.time_s[i] > 110][0]
    assert B.needs_review[first_after]


def test_states_do_not_depend_on_piece_length(ecg):
    s = dsp.preprocess(*ecg)
    r = dsp.detect_beats(s)
    a, old = Q.cell_features(s, r)[1], Q._PIECE
    try:
        Q._PIECE = 60
        b = Q.cell_features(s, r)[1]
    finally:
        Q._PIECE = old
    assert np.allclose(a[:, [0, 1, 2, 6, 7, 8]], b[:, [0, 1, 2, 6, 7, 8]]) and np.median(np.abs(a - b)) < 0.05


def test_edge_inputs(pred, ecg):
    x, fs = ecg
    for y in (np.full(20 * FS, np.nan), np.zeros(20 * FS)):
        assert analyze(y, FS, pred, gate=GATE).beats.empty
    z = x.copy(); z[int(70 * fs):int(100 * fs)] = np.nan  # missing samples
    B = analyze(z, fs, pred, gate=GATE).beats
    assert not B[(B.time_s > 76) & (B.time_s < 94)]["class"].isin(list("SV")).any()
    for n in (0, 1, 4):
        assert Q.cell_features(np.zeros(FS * 20), np.arange(n) * FS + FS)[1].shape[1] == len(Q.CELL_NAMES)


def test_segments_cover_the_recording_end():
    assert Q.segments(np.array([0, 1, 1, 0, 2], np.int8), 9 * FS) == [(2.0, 6.0, 1), (8.0, 9.0, 2)]
