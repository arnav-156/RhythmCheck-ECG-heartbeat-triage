"""Round-4 P2: CORE (DS1 + svdb) re-extracted with the canonical fiducial (dsp.align_beats) applied to
the reference annotations, so training windows are aligned exactly as served detections will be.
Writes data/cache/core_aligned.npz. Usage: python -m scripts.core_r4"""
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features


def main():
    out = {k: [] for k in ("wave", "feat", "y", "rec", "rhythm")}
    rh_ds1 = None
    for root, recs in ((Path("data/mitdb"), [str(r) for r in data.DS1]),
                       (Path("data/svdb"), sorted(p.stem for p in Path("data/svdb").glob("*.hea")))):
        for rec in recs:
            raw, fs, lead, samples, y, rhythm = data.load_annotated(root / rec)
            s = dsp.preprocess(raw, fs)
            s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(s) - 1)
            w, f = features.extract(s, dsp.align_beats(s, s360))
            out["wave"].append(w); out["feat"].append(f); out["y"].append(y)
            out["rec"].append(np.full(len(y), int(rec))); out["rhythm"].append(rhythm)
            print(rec, len(y), flush=True)
    np.savez_compressed("data/cache/core_aligned.npz", **{k: np.concatenate(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
