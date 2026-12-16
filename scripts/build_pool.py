"""Extract beats of an extra annotated database into data/cache/pool_<db>.npz.

Same alignment and features as scripts/build_dataset.py (reference beats refined with
dsp.refine_peaks, 360 Hz). Also stores per-beat rhythm strings. For mitdb it stores only the
rhythm strings (in beats.npz order), because the beats themselves are already in beats.npz.

Usage: python scripts/build_pool.py svdb|incartdb|mitdb
"""
import sys
import time
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features

# record ids must not collide across databases: svdb 800-894, mitdb 100-234, incartdb I01 -> 1001
RID = {"svdb": int, "incartdb": lambda s: 1000 + int(s[1:]), "mitdb": int}


def main(db):
    root = Path("data") / db
    recs = [str(r) for r in data.DS1 + data.DS2] if db == "mitdb" else sorted(p.stem for p in root.glob("*.hea"))
    out = {k: [] for k in ["wave", "feat", "y", "rec", "rhythm"]}
    for rec in recs:
        t0 = time.time()
        raw, fs, lead, samples, y, rhythm = data.load_annotated(root / rec)
        out["y"].append(y); out["rec"].append(np.full(len(y), RID[db](rec))); out["rhythm"].append(rhythm)
        if db != "mitdb":
            sig = dsp.preprocess(raw, fs)
            s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(sig) - 1)
            w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
            out["wave"].append(w); out["feat"].append(f)
        print(f"{db}/{rec} lead={lead} fs={fs} beats={len(y)} ({time.time() - t0:.1f}s)", flush=True)
    out = {k: np.concatenate(v) for k, v in out.items() if v}
    np.savez_compressed(f"data/cache/pool_{db}.npz", **out)


if __name__ == "__main__":
    main(sys.argv[1])
