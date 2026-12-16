"""Quantify the trap: identical model + features, two splits of the same 44 records.

1. Intra-patient (WRONG): random 80/20 split of beats -> the same patients are in train and test.
2. Inter-patient (RIGHT): train DS1, test DS2.
Writes results/trap_demo.json.
"""
import json
from pathlib import Path

import numpy as np
from sklearn.model_selection import train_test_split

from rhythmcheck import data, metrics, model as M


def main():
    d = np.load("data/cache/beats.npz")
    X, y, rec = d["feat"], d["y"], d["rec"]
    cols = M.FEATURE_SETS["all"]
    out = {}
    tr, te = train_test_split(np.arange(len(y)), test_size=0.2, stratify=y, random_state=0)
    for name, (a, b) in {"intra_patient_random_split": (tr, te),
                         "inter_patient_DS1_DS2": (np.where(np.isin(rec, data.DS1))[0],
                                                   np.where(np.isin(rec, data.DS2))[0])}.items():
        m = M.fit_lgbm(X[a][:, cols], y[a], 1.0, seed=0)
        r = metrics.per_class(y[b], M.proba(m, X[b][:, cols]).argmax(1))
        out[name] = {"accuracy": r["accuracy"], "macro_f1_NSV": r["macro_f1_NSV"],
                     **{f"{c}_{k}": r[c][k] for c in "SVF" for k in ("se", "ppv")},
                     "patients_in_both": int(len(set(rec[a]) & set(rec[b])))}
        print(name, {k: round(v, 3) for k, v in out[name].items()})
    Path("results/trap_demo.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
