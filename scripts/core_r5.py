"""Round-5 P3 (train where you serve): CORE (DS1 + svdb) re-extracted at the app detector's own fiducial.
Each reference beat matched by dsp.detect_beats within 150 ms takes the detector position for its window,
features and context; unmatched reference beats keep the refined reference position (labels stay 1:1).
Writes data/cache/core_detfid.npz (same keys as core_aligned.npz). Usage: python -m scripts.core_r5"""
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features, metrics


def positions(sig, s360):
    ref = dsp.refine_peaks(sig, s360)
    det = dsp.detect_beats(sig)
    ri, di = metrics.match_peaks(ref, det, int(0.15 * data.FS)) if len(det) else ([], [])
    pos = ref.copy()
    pos[np.asarray(ri, int)] = det[np.asarray(di, int)]
    return pos, len(ri) / max(1, len(ref)), np.abs(pos - ref)


def main():
    out = {k: [] for k in ("wave", "feat", "y", "rec", "rhythm")}
    moved = []
    for root, recs in ((Path("data/mitdb"), [str(r) for r in data.DS1]),
                       (Path("data/svdb"), sorted(p.stem for p in Path("data/svdb").glob("*.hea")))):
        for rec in recs:
            raw, fs, lead, samples, y, rhythm = data.load_annotated(root / rec)
            s = dsp.preprocess(raw, fs)
            s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(s) - 1)
            pos, frac, shift = positions(s, s360)
            assert np.all(np.diff(pos) > 0), rec
            w, f = features.extract(s, pos)
            out["wave"].append(w); out["feat"].append(f); out["y"].append(y)
            out["rec"].append(np.full(len(y), int(rec))); out["rhythm"].append(rhythm)
            moved.append(shift)
            print(rec, len(y), round(frac, 4), flush=True)
    sh = np.concatenate(moved) * 1000 / data.FS
    y = np.concatenate(out["y"])
    for c, n in ((0, "N"), (1, "S"), (2, "V")):
        print(n, "fraction moved > 20 ms:", round(float((sh[y == c] > 20).mean()), 3))
    np.savez_compressed("data/cache/core_detfid.npz", **{k: np.concatenate(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
