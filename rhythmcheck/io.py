"""Parsing and validation of user-supplied ECG files. Raises InputError with a readable message."""
import io
import tempfile
from pathlib import Path

import numpy as np

MIN_SECONDS, MAX_SECONDS = 8, 30 * 60
MIN_FS, MAX_FS = 100, 2000


class InputError(ValueError):
    pass


def _validate(sig, fs):
    sig = np.asarray(sig, dtype=np.float64).ravel()
    if not (MIN_FS <= fs <= MAX_FS):
        raise InputError(f"Sampling rate {fs:g} Hz is outside the supported {MIN_FS}-{MAX_FS} Hz range.")
    finite = np.isfinite(sig)
    if finite.mean() < 0.95:
        raise InputError("More than 5 % of the samples are missing or non-numeric.")
    if not finite.all():  # interpolate small gaps
        idx = np.arange(len(sig))
        sig = np.interp(idx, idx[finite], sig[finite])
    dur = len(sig) / fs
    if dur < MIN_SECONDS:
        raise InputError(f"Segment is {dur:.1f} s long; at least {MIN_SECONDS} s are needed.")
    if dur > MAX_SECONDS:
        raise InputError(f"Segment is {dur/60:.1f} min long; the limit is {MAX_SECONDS//60} min. Trim it first.")
    if np.ptp(sig) == 0 or np.std(sig) < 1e-9:
        raise InputError("The signal is flat (no variation); is this the right column?")
    return sig


def load_csv(data: bytes, fs: float | None = None, column: str | int | None = None):
    """CSV/TXT with one signal column, or a time column + signal column(s). Header optional.

    If the first column is strictly increasing and fs is not given, it is treated as time in
    seconds (or milliseconds when steps are > 0.5) and fs is inferred from it.
    Returns (signal, fs, column_name).
    """
    import pandas as pd
    try:
        text = data.decode("utf-8-sig", errors="replace")
        head = "\n".join(text.splitlines()[:20])
        sep = next((d for d in (",", ";", "\t") if d in head), r"\s+")
        df = pd.read_csv(io.StringIO(text), sep=sep, header=None, engine="c" if len(sep) == 1 else "python")
    except Exception as e:  # noqa: BLE001 - any parser failure is a user input problem
        raise InputError(f"Could not parse the file as CSV ({type(e).__name__}).") from e
    if df.empty:
        raise InputError("The file is empty.")
    first = df.iloc[0]
    if pd.to_numeric(first, errors="coerce").isna().any():  # header row
        df.columns = [str(c).strip().strip("'\"") for c in first]
        df = df.iloc[1:]
    else:
        df.columns = [f"col{i}" for i in range(df.shape[1])]
    df = df.apply(pd.to_numeric, errors="coerce").dropna(axis=1, how="all")
    if df.shape[1] == 0 or len(df) == 0:
        raise InputError("No numeric columns found.")
    cols = list(df.columns)
    time_col = None
    c0 = df[cols[0]].to_numpy()
    if df.shape[1] > 1 and np.all(np.diff(c0[np.isfinite(c0)]) > 0):
        time_col = cols[0]
        if fs is None:
            step = float(np.median(np.diff(c0)))
            fs = 1.0 / (step / 1000 if step > 0.5 else step)
    sig_cols = [c for c in cols if c != time_col]
    if column is not None:
        if isinstance(column, int):
            column = sig_cols[column] if column < len(sig_cols) else None
        if column not in sig_cols:
            raise InputError(f"Column {column!r} not found; available: {sig_cols}")
        chosen = column
    else:
        pref = [c for c in sig_cols if str(c).upper().replace("'", "") in ("MLII", "II", "ECG", "LEAD II")]
        chosen = pref[0] if pref else sig_cols[0]
    if fs is None:
        raise InputError("Sampling rate unknown: enter it, or include a time column.")
    return _validate(df[chosen].to_numpy(), float(fs)), round(float(fs), 3), str(chosen)


def load_wfdb(files: dict[str, bytes]):
    """files: {filename: bytes} containing one .hea, its .dat, and optionally an .atr.

    Returns (signal, fs, lead_name, reference annotations or None).
    """
    import wfdb
    heas = [n for n in files if n.lower().endswith(".hea")]
    if len(heas) != 1:
        raise InputError("Upload exactly one .hea header together with its signal file(s).")
    name = Path(heas[0]).stem
    with tempfile.TemporaryDirectory() as d:
        for n, b in files.items():
            (Path(d) / Path(n).name).write_bytes(b)
        try:
            rec = wfdb.rdrecord(str(Path(d) / name))
        except Exception as e:  # noqa: BLE001
            raise InputError(f"Could not read the WFDB record ({type(e).__name__}: {e}). "
                             "Did you upload the .dat file named in the header?") from e
        ann = None
        if any(n.lower().endswith(".atr") for n in files):
            try:
                a = wfdb.rdann(str(Path(d) / name), "atr")
                ann = (np.asarray(a.sample), list(a.symbol))
            except Exception:  # noqa: BLE001 - annotations are optional
                ann = None
    names = [s.upper() for s in rec.sig_name]
    ch = next((names.index(l) for l in ("MLII", "II") if l in names), 0)  # 12-lead files: lead II
    sig = rec.p_signal[:, ch] if rec.p_signal is not None else rec.d_signal[:, ch]
    if len(sig) > MAX_SECONDS * rec.fs:  # long Holter record: keep the first 30 min
        sig = sig[: int(MAX_SECONDS * rec.fs)]
    return _validate(sig, float(rec.fs)), float(rec.fs), rec.sig_name[ch], ann
