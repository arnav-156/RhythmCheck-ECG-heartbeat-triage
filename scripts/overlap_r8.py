"""Do LTSTDB records share recordings with edb? Best correlation of any 300-beat stretch of beat intervals (positions only, no class).
Positive controls: the ten LTSTDB records whose header declares the overlap. Usage: python -m scripts.overlap_r8"""
import json
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

W, STEP = 300, 150


def intervals(p):
    import wfdb
    warnings.simplefilter("ignore")
    a = wfdb.rdann(str(p), "atr")
    s = np.asarray(a.sample)[[i for i, c in enumerate(a.symbol) if c in "NLRejAaJSVEF/fQB"]]
    d = np.diff(s).astype(np.float32)
    return d - np.convolve(d, np.ones(31) / 31, mode="same")  # beat-to-beat variation, not heart rate


def unit(x):
    x = np.clip(x, -60, 60); x = x - x.mean(-1, keepdims=True)
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-6)


def best(rec):
    a = intervals(Path("data/ltstdb") / rec)
    A = unit(np.lib.stride_tricks.sliding_window_view(a, W)[:, :])  # every lag
    top = (0.0, "")
    for p in sorted(Path("data/edb").glob("*.atr")):
        e = intervals(p.with_suffix(""))
        B = unit(np.stack([e[i:i + W] for i in range(0, len(e) - W, STEP * 4)]))
        c = float((A @ B.T).max())
        top = max(top, (c, p.stem))
    return rec, top


if __name__ == "__main__":
    recs = [p.stem for p in sorted(Path("data/ltstdb").glob("*.hea"))]
    hdr = {r: "European" in Path(f"data/ltstdb/{r}.hea").read_text(errors="replace") for r in recs}
    with ProcessPoolExecutor(3) as ex:
        R = dict(ex.map(best, recs))
    out = {r: {"r": round(c, 4), "edb": e, "header_declares": hdr[r]} for r, (c, e) in R.items()}
    for r, v in sorted(out.items(), key=lambda x: -x[1]["r"]):
        print(r, v)
    Path("benchmarks/r8_overlap.json").write_text(json.dumps(out, indent=1))
