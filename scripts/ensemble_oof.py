"""E5: score probability-averaged ensembles from saved DS1 out-of-fold predictions.

All configs use GroupKFold(shuffle, random_state=seed) on the same records, so OOF arrays align.
Usage: python -m scripts.ensemble_oof NAME=cfgA+cfgB [...]
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

from scripts.experiments import load_ds1, summarize


def main():
    _, feat, y, rec = load_ds1()
    res_path = Path("results/cv_results.json")
    for arg in sys.argv[1:]:
        name, parts = arg.split("=")
        oofs = [np.load(f"results/oof/{p}.npy") for p in parts.split("+")]
        n = min(len(o) for o in oofs)
        per_seed = []
        for seed in range(n):
            folds = np.zeros(len(y), int)
            for k, (_, te) in enumerate(GroupKFold(5, shuffle=True, random_state=seed).split(feat, y, rec)):
                folds[te] = k
            per_seed.append(summarize(y, np.mean([o[seed] for o in oofs], 0), folds))
        agg = {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))]
               for k in per_seed[0]}
        agg["seconds"] = 0
        allres = json.loads(res_path.read_text())
        allres[name] = agg
        res_path.write_text(json.dumps(allres, indent=1))
        np.save(f"results/oof/{name}.npy", np.stack([np.mean([o[s] for o in oofs], 0) for s in range(n)]))
        print(name, {k: round(v[0], 3) for k, v in agg.items() if k != "seconds"})


if __name__ == "__main__":
    main()
