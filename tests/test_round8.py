"""Round 8. The app deploys no validity gate (all were rejected): the first tests fix what it does today, including its known
failure. The others cover the research code path with the rejected gate G3, so a later round starts from working code."""
from pathlib import Path

import numpy as np
import pytest

from rhythmcheck import dsp, validity as Q
from rhythmcheck.data import FS
from rhythmcheck.io import load_csv
from rhythmcheck.pipeline import UNAVAILABLE, Predictor, analyze
from scripts.corrupt_r8 import corrupt

NSTDB = pytest.mark.skipif(not Path("data/nstdb/em.dat").exists(), reason="needs the MIT-BIH noise stress data")
GATE = Q.Gate.load("results/r8/gate_g3_rejected")


@pytest.fixture(scope="module")
def pred():
    return Predictor.load("models")


@pytest.fixture(scope="module")
def ecg():
    """3 min at 360 Hz with ventricular beats (demo excerpt of record 208 or the first demo, repeated)."""
    p = [p for p in sorted(Path("demo").glob("*.csv")) if "208" in p.name] or sorted(Path("demo").glob("*.csv"))
    x, fs, _ = load_csv(p[0].read_bytes())
    return np.tile(x, 3), fs


def test_deployed_flatline_gives_no_beats_and_an_honest_warning(pred, ecg):
    assert analyze(np.zeros(60 * FS), FS, pred).beats.empty
    x, fs = ecg
    a = analyze(corrupt(x, fs, "off_flat", int(60 * fs), int(120 * fs), np.random.default_rng(0)), fs, pred)
    assert not ((a.beats.time_s > 62) & (a.beats.time_s < 118)).any()
    w = [w for w in a.warnings if "flat" in w]
    assert w and "artefact" in w[0] and "are missing" not in w[0]


@pytest.mark.xfail(strict=True, reason="known failure of the deployed S2: noise of a removed electrode is named N or V (round 8, no gate passed)")
@pytest.mark.parametrize("kind", ["off_white20", pytest.param("off_residue", marks=NSTDB)])
def test_deployed_known_failure_removed_electrode(pred, ecg, kind):
    x, fs = ecg
    B = analyze(corrupt(x, fs, kind, int(60 * fs), int(120 * fs), np.random.default_rng(0)), fs, pred).beats
    assert not B[(B.time_s > 66) & (B.time_s < 114)]["class"].isin(["N", "V"]).any()


@NSTDB
def test_severe_artefact_keeps_real_ventricular_beats_in_review(pred, ecg):
    """Beats in heavy electrode-motion noise stay listed and reviewable, with and without the gate."""
    x, fs = ecg
    y = corrupt(x, fs, "em_0dB", int(60 * fs), int(120 * fs), np.random.default_rng(0))
    a, b = analyze(y, fs, pred).beats, analyze(y, fs, pred, gate=GATE).beats
    assert len(a) == len(b)
    inside = (a.time_s > 62) & (a.time_s < 118)
    assert inside.sum() > 30 and (b[inside.to_numpy()].needs_review.mean() >= a[inside].needs_review.mean() - 1e-9)


def test_without_a_gate_nothing_changes(pred, ecg):
    a = analyze(*ecg, pred)
    assert a.invalid == [] and "model_class" not in a.beats and set(a.beats["class"]) <= set("NSVFQ")
    b = analyze(*ecg, pred, gate=GATE)  # clean signal: the gate must be invisible
    assert b.invalid == [] and a.beats.equals(b.beats)


@pytest.mark.parametrize("kind", ["off_flat", "off_lsb", "off_white20", "off_drift", "rail", pytest.param(
    "off_white50", marks=pytest.mark.xfail(strict=True, reason="G3 finds 92 % of this kind, one of the reasons it was rejected"))])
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
    for y in (np.full(20 * FS, np.nan), np.zeros(20 * FS), np.zeros(0), np.ones(1), np.ones(FS - 1)):
        for g in (None, GATE):
            a = analyze(y, FS, pred, gate=g)
            assert a.beats.empty and a.warnings
    z = x.copy(); z[int(70 * fs):int(100 * fs)] = np.nan  # missing samples
    B = analyze(z, fs, pred, gate=GATE).beats
    assert not B[(B.time_s > 76) & (B.time_s < 94)]["class"].isin(list("SV")).any()
    for n in (0, 1, 4):
        assert Q.cell_features(np.zeros(FS * 20), np.arange(n) * FS + FS)[1].shape[1] == len(Q.CELL_NAMES)


def test_segments_cover_the_recording_end():
    assert Q.segments(np.array([0, 1, 1, 0, 2], np.int8), 9 * FS) == [(2.0, 6.0, 1), (8.0, 9.0, 2)]


def test_upload_with_a_flat_middle_end_to_end(pred, ecg):
    """CSV bytes as uploaded -> reader -> pipeline -> downloadable table."""
    x, fs = ecg
    y = corrupt(x, fs, "off_flat", int(60 * fs), int(120 * fs), np.random.default_rng(0))
    sig, f, _ = load_csv(("time_s,ecg\n" + "\n".join(f"{i / fs:.6f},{v:.4f}" for i, v in enumerate(y))).encode())
    a = analyze(sig, f, pred)
    assert abs(f - fs) < 1 and any("flat" in w for w in a.warnings)
    assert not ((a.beats.time_s > 62) & (a.beats.time_s < 118)).any() and len(a.beats) > 100
    assert a.beats.to_csv(index=False).count("\n") == len(a.beats) + 1
