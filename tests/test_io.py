import numpy as np
import pytest

from rhythmcheck.io import InputError, load_csv


def _csv(rows):
    return "\n".join(",".join(map(str, r)) for r in rows).encode()


def test_single_column_needs_fs():
    data = _csv([[np.sin(i / 10)] for i in range(5000)])
    with pytest.raises(InputError, match="Sampling rate"):
        load_csv(data)
    sig, fs, _ = load_csv(data, fs=360)
    assert len(sig) == 5000 and fs == 360


def test_time_column_infers_fs_and_header():
    t = np.arange(3000) / 250
    data = ("time,MLII,V5\n" + "\n".join(f"{a},{np.sin(a*7)},{np.cos(a)}" for a in t)).encode()
    sig, fs, col = load_csv(data)
    assert fs == 250 and col == "MLII" and len(sig) == 3000


def test_millisecond_time_column():
    t = np.arange(3000) * 4.0  # ms, 250 Hz
    sig, fs, _ = load_csv(_csv([[a, np.sin(a)] for a in t]))
    assert fs == 250


@pytest.mark.parametrize("payload,msg", [
    (b"", "empty|parse"),
    (b"a,b\nx,y\nz,w\n", "numeric"),
    (_csv([[1.0]] * 5000), "flat"),
    (_csv([[np.sin(i)] for i in range(100)]), "at least"),
])
def test_bad_inputs_raise_readable_errors(payload, msg):
    with pytest.raises(InputError, match=msg):
        load_csv(payload, fs=360)


def test_semicolon_separator_and_nan_gaps():
    vals = [np.sin(i / 20) for i in range(4000)]
    vals[100] = "nan"
    data = "\n".join(f"{i};{v}" for i, v in enumerate(vals)).encode()
    sig, fs, _ = load_csv(data, fs=360)
    assert np.isnan(sig).sum() == 1 and len(sig) == 4000  # gaps kept for analyze() to flag (D1 policy)


def test_out_of_range_fs():
    with pytest.raises(InputError, match="outside"):
        load_csv(_csv([[np.sin(i)] for i in range(5000)]), fs=20)
