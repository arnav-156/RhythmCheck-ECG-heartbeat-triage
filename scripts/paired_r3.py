"""Post-hoc reporting on a finished locked run (no model is refit or re-chosen): paired subject
bootstrap of round 3 vs round 2 recall, per-subject recall spread and error counts.

Usage: python -m scripts.paired_r3 edb|ltafdb   (reads results/final_r3_<bench>.json)
"""
import json
import sys
from pathlib import Path

import numpy as np

from scripts.benchmark_r3 import subject_of


def main(bench):
    o = json.loads(Path(f"results/final_r3_{bench}.json").read_text())
    a, b = o["models"]["round3"]["per_subject"], o["models"]["round2"]["per_subject"]
    recs = sorted(a)
    subj = np.array([subject_of(bench, r) for r in recs])
    A = np.array([[a[r]["S"][0], a[r]["S"][1], a[r]["V"][0], a[r]["V"][1]] for r in recs], float)
    B = np.array([[b[r]["S"][1], b[r]["V"][1]] for r in recs], float)
    us = np.unique(subj)
    idx = [np.where(subj == s)[0] for s in us]
    rng, d = np.random.default_rng(0), {"S_se": [], "V_se": []}
    for _ in range(2000):
        k = np.concatenate([idx[i] for i in rng.integers(0, len(us), len(us))])
        d["S_se"].append((A[k, 1].sum() - B[k, 0].sum()) / max(1, A[k, 0].sum()))
        d["V_se"].append((A[k, 3].sum() - B[k, 1].sum()) / max(1, A[k, 2].sum()))
    out = {"paired_delta_round3_minus_round2": {k: np.percentile(v, [2.5, 50, 97.5]).round(4).tolist() for k, v in d.items()}}
    for c, j in (("S", 0), ("V", 2)):
        rs = [A[subj == s, j + 1].sum() / A[subj == s, j].sum() for s in us if A[subj == s, j].sum() >= 5]
        out[f"subjects_with_5plus_{c}"] = {"n": len(rs), "median_recall": float(np.median(rs)) if rs else None,
                                           "below_50pct": int(sum(x < .5 for x in rs))}
    for n in ("round3", "round2"):
        c = np.array(o["models"][n]["confusion"])
        out[n] = {"false_S": int(c[:, 1].sum() - c[1, 1]), "false_V": int(c[:, 2].sum() - c[2, 2]),
                  "S_to_V": int(c[1, 2]), "V_to_S": int(c[2, 1]), "F_row": c[3].tolist()}
    Path(f"results/final_r3_{bench}_paired.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
