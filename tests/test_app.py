"""WFDB upload path and a headless run of the Streamlit app (streamlit.testing)."""
from pathlib import Path

import numpy as np
import pytest
import wfdb

from rhythmcheck.io import load_wfdb

ROOT = Path(__file__).parent.parent


def _wfdb_bytes(tmp_path, names, fs=257):
    t = np.arange(fs * 20) / fs
    sig = np.column_stack([np.sin(2 * np.pi * (k + 1) * t) * (k + 1) for k in range(len(names))])
    wfdb.wrsamp("rec", fs=fs, units=["mV"] * len(names), sig_name=names, p_signal=sig, fmt=["16"] * len(names),
                write_dir=str(tmp_path))
    wfdb.wrann("rec", "atr", np.array([100, 400]), np.array(["N", "A"]), write_dir=str(tmp_path))
    return {p.name: p.read_bytes() for p in tmp_path.iterdir()}, sig


def test_wfdb_upload_prefers_lead_ii_and_reads_annotations(tmp_path):
    files, sig = _wfdb_bytes(tmp_path, ["I", "II", "III"])
    x, fs, lead, ann = load_wfdb(files)
    assert lead == "II" and fs == 257
    assert np.allclose(x, sig[:, 1], atol=1e-2)
    assert list(ann[1]) == ["N", "A"]


def test_app_runs_headless_with_demo():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception
    assert len(at.metric) > 0  # the default demo was analysed (beat counts shown)
    text = " ".join(e.value for e in at.error) + " ".join(m.value for m in at.markdown)
    assert "not a diagnostic" in text.lower() or "research" in text.lower()
