"""Extract beats for DS1 + DS2 into data/cache/beats.npz.

Beat positions = reference annotations refined with dsp.refine_peaks (same alignment as at
inference). Also runs the QRS detector on every record and stores detector-matched beats for the
end-to-end evaluation.
"""
import time
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, features, metrics

TOL = int(0.15 * data.FS)


def main():
    out = {k: [] for k in ["wave", "feat", "y", "rec", "e2e_wave", "e2e_feat", "e2e_y", "e2e_rec"]}
    det_stats = {}
    for rec in data.DS1 + data.DS2:
        t0 = time.time()
        raw, fs, samples, labels = data.load_record(rec)
        sig = dsp.preprocess(raw, fs)
        r = dsp.refine_peaks(sig, samples)
        w, f = features.extract(sig, r)
        out["wave"].append(w); out["feat"].append(f); out["y"].append(labels)
        out["rec"].append(np.full(len(labels), rec))
        # end-to-end: detected beats, labelled by matching reference annotation (150 ms window)
        det = dsp.detect_beats(sig)
        ri, di = metrics.match_peaks(samples, det, TOL)
        w2, f2 = features.extract(sig, det)  # features computed on *all* detected beats
        out["e2e_wave"].append(w2[di]); out["e2e_feat"].append(f2[di])
        out["e2e_y"].append(labels[ri]); out["e2e_rec"].append(np.full(len(ri), rec))
        det_stats[rec] = (len(samples), len(det), len(ri))
        print(f"{rec}: {len(labels)} beats, detector Se={len(ri)/len(samples):.4f} "
              f"+P={len(ri)/max(1,len(det)):.4f} ({time.time()-t0:.1f}s)")
    Path("data/cache").mkdir(parents=True, exist_ok=True)
    np.savez_compressed("data/cache/beats.npz", **{k: np.concatenate(v) for k, v in out.items()},
                        det_stats=np.array([[k, *v] for k, v in det_stats.items()]))


if __name__ == "__main__":
    main()
