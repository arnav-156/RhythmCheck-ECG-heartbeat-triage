"""Export 60 s demo excerpts from DS2 (unseen-patient) records to demo/ as CSV + reference labels.

MIT-BIH Arrhythmia Database: Moody & Mark, PhysioNet, ODC Attribution License v1.0.
"""
import json
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data

DEMOS = [  # record, class to centre the excerpt on, description
    (100, None, "Mostly normal sinus rhythm"),
    (233, 2, "Frequent ventricular ectopic beats (PVCs)"),
    (232, 1, "Supraventricular ectopic beats with long pauses"),
    (213, 3, "Fusion beats"),
    (105, None, "Very noisy recording (hard case)"),
    (210, 2, "Atrial fibrillation with ventricular ectopy"),
]
SECONDS = 60


def main():
    out = Path("demo")
    out.mkdir(exist_ok=True)
    index = []
    for rec, cls, desc in DEMOS:
        path = f"data/mitdb/{rec}"
        r = wfdb.rdrecord(path)
        ch = r.sig_name.index("MLII")
        ann = wfdb.rdann(path, "atr")
        n = SECONDS * r.fs
        if cls is None:
            start = 60 * r.fs if rec == 105 else 0
        else:
            idx = np.array([s for s, sym in zip(ann.sample, ann.symbol) if data.AAMI.get(sym) == cls])
            starts = np.arange(0, len(r.p_signal) - n, r.fs * 5)
            start = int(starts[np.argmax([((idx >= s) & (idx < s + n)).sum() for s in starts])])
        sig = r.p_signal[start:start + n, ch]
        t = np.arange(len(sig)) / r.fs
        np.savetxt(out / f"mitdb_{rec}.csv", np.column_stack([t, sig]), delimiter=",",
                   header="time_s,MLII", comments="", fmt=["%.5f", "%.4f"])
        keep = [(int(s - start), sym) for s, sym in zip(ann.sample, ann.symbol)
                if start <= s < start + n and sym in data.AAMI]
        (out / f"mitdb_{rec}.json").write_text(json.dumps(
            {"record": rec, "start_s": start / r.fs, "fs": r.fs,
             "samples": [k[0] for k in keep], "labels": [data.CLASSES[data.AAMI[k[1]]] for k in keep]}))
        counts = {c: sum(1 for k in keep if data.CLASSES[data.AAMI[k[1]]] == c) for c in data.CLASSES}
        index.append({"file": f"mitdb_{rec}.csv", "record": rec, "description": desc,
                      "start_s": start / r.fs, "reference_counts": counts})
        print(rec, desc, counts)
    (out / "index.json").write_text(json.dumps(index, indent=1))


if __name__ == "__main__":
    main()
