"""Average round-2 OOF probability arrays (same patient folds per seed) and score them with the
round-2 summary. Usage: python -m scripts.ensemble_r2 NAME_A NAME_B [...]"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

from rhythmcheck import model as M
from scripts.experiments_r2 import load_pool, strata, summarize


def main(names):
    _, X, y, rec, rhythm = load_pool()
    st, _ = strata(y, rec, rhythm)
    P = np.mean([np.load(f"results/oof_r2/{n}.npy") for n in names], 0)
    per_seed = []
    for seed, p in enumerate(P):
        folds = np.zeros(len(y), int)
        for k, (_, te) in enumerate(GroupKFold(5, shuffle=True, random_state=seed).split(X, y, rec)):
            folds[te] = k
        per_seed.append(summarize(y, p, folds, rec, st))
    agg = {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))] for k in per_seed[0]}
    name = "E_" + "+".join(names)
    agg["config"] = ["ensemble", names, "pool"]
    path = Path("results/cv_r2.json")
    allres = json.loads(path.read_text())
    allres[name] = agg
    path.write_text(json.dumps(allres, indent=1))
    np.save(f"results/oof_r2/{name}.npy", P.astype(np.float32))
    keys = ["score", "ds1_S_se", "ds1_S_ppv", "svdb_S_se", "svdb_S_ppv", "highS_S_se", "ds1_V_se", "svdb_V_se",
            "af_S_false_rate", "ece_temp", "capture@0.5", "review@0.5"]
    print(name, {k: round(agg[k][0], 3) for k in keys}, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
