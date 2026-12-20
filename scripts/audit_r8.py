"""Round-8 root-cause audit on development data only (DS1): what S2's pipeline does with dead or corrupted signal.
Usage: python -m scripts.audit_r8 trace
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp
from rhythmcheck.pipeline import Predictor, analyze
from scripts.corrupt_r8 import KEEPS_ECG, NO_ECG, corrupt

RES = Path("results/r8")
MIN = 10  # minutes analysed per record; the failure covers minutes 4 to 7


def _trace(rec):
    import wfdb
    r = wfdb.rdrecord(f"data/mitdb/{rec}", channels=[0], sampto=MIN * 60 * 360)
    raw, fs, pred, out = r.p_signal[:, 0], r.fs, Predictor.load("models"), {}
    for kind in ("none", *NO_ECG, *KEEPS_ECG, "whole_residue"):
        a, b = (0, len(raw)) if kind == "whole_residue" else (4 * 60 * fs, 7 * 60 * fs)
        x = raw if kind == "none" else corrupt(raw, fs, "off_residue" if kind == "whole_residue" else kind, a, b, np.random.default_rng(int(rec)))
        z = analyze(x, fs, pred)
        B, sig = z.beats, z.signal
        m = (B.time_s > a / fs + 1) & (B.time_s < b / fs - 1) if len(B) else np.zeros(0, bool)
        q = B[m] if len(B) else B
        amp = lambda s: float(np.median([np.ptp(sig[max(0, i - 18):i + 29]) for i in s])) if len(s) else None
        ni = dsp.noise_index(sig, B["sample"].to_numpy()) if len(B) else np.array([np.nan])
        out[kind] = {"minutes": (b - a) / fs / 60, "detections": int(len(q)), **{c: int((q["class"] == c).sum()) if len(q) else 0 for c in "NSVFQ"},
                     "confident_N": int(((q["class"] == "N") & ~q.needs_review).sum()) if len(q) else 0,
                     "amp_inside": amp(q["sample"]) if len(q) else None, "amp_outside": amp(B[~m]["sample"]) if len(B) else None,
                     "noise_index_inside": float(np.nanmedian(ni[a // fs // 10:b // fs // 10])), "flat_fraction": dsp.flat_fraction(x, fs),
                     "warnings": [w[:60] for w in z.warnings]}
    return rec, out


def trace():
    recs = [str(r) for r in data.DS1]
    with ProcessPoolExecutor(5) as ex:
        R = dict(ex.map(_trace, recs))
    agg = {}
    for k in R[recs[0]]:
        q = [R[r][k] for r in recs]
        h = sum(x["minutes"] for x in q) / 60
        n = sum(x["detections"] for x in q)
        agg[k] = {"detections_per_min": n / h / 60, **{f"share_{c}": sum(x[c] for x in q) / max(1, n) for c in "NSV"}, "V_per_h": sum(x["V"] for x in q) / h,
                  "confident_N_per_h": sum(x["confident_N"] for x in q) / h, "records_with_flat_warning": sum(any("is flat" in w for w in x["warnings"]) for x in q),
                  "records_with_noise_warning": sum(any("High noise" in w for w in x["warnings"]) for x in q), "records_without_any_warning": sum(not x["warnings"] for x in q),
                  "median_amp_ratio": float(np.median([x["amp_inside"] / x["amp_outside"] for x in q if x["amp_inside"] and x["amp_outside"]] or [np.nan])),
                  "median_noise_index": float(np.nanmedian([x["noise_index_inside"] for x in q]))}
        print(f"{k:14s}", {a: round(v, 3) for a, v in agg[k].items()}, flush=True)
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "audit_trace.json").write_text(json.dumps({"records": R, "pooled": agg}, indent=1))


if __name__ == "__main__":
    {"trace": trace}[sys.argv[1]]()
