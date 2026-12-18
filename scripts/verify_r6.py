"""Round-6 verification (Phase 7). Development data only. Writes results/verify_r6.json.

Usage:
  python -m scripts.verify_r6               # latency, RAM 24 h, corrupted inputs, determinism, model files
  python -m scripts.verify_r6 dump OUT.npz  # every demo through analyze(); used for clean-venv and round-5 parity
  python -m scripts.verify_r6 compare A.npz B.npz

Reuses scripts/verify_r5 (same checks, same thresholds). Adds: deployed model files byte-identical to the
round-5 release (165489f), and parity of analyze() output across code versions/environments.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
R5 = "165489f"


def dump(out):
    from rhythmcheck.io import load_csv
    from rhythmcheck.pipeline import Predictor, analyze
    pred, o = Predictor.load(ROOT / "models"), {}
    for f in sorted((ROOT / "demo").glob("*.csv")):
        sig, fs, _ = load_csv(f.read_bytes())
        b = analyze(sig, fs, pred).beats
        for c in b.columns:
            v = b[c].to_numpy()
            o[f"{f.stem}|{c}"] = v.astype(str) if v.dtype == object else v
    np.savez(out, **o)


def compare(a, b):
    A, B = np.load(a), np.load(b)
    res = {"same_keys": sorted(A.files) == sorted(B.files), "max_abs_diff": 0.0, "mismatched": []}
    for k in set(A.files) & set(B.files):
        x, y = A[k], B[k]
        if x.shape != y.shape:
            res["mismatched"].append(k)
        elif x.dtype.kind in "fc":
            d = float(np.nanmax(np.abs(x - y))) if x.size else 0.0
            res["max_abs_diff"] = max(res["max_abs_diff"], d)
            if d > 0 or not np.array_equal(np.isnan(x), np.isnan(y)):
                res["mismatched"].append(k)
        elif not np.array_equal(x, y):
            res["mismatched"].append(k)
    res["identical"] = res["same_keys"] and not res["mismatched"]
    print(json.dumps(res))
    return res


def main():
    from scripts import verify_r5
    out = verify_r5.main(ROOT / "results" / "verify_r6.json")  # same checks; round-5's own file is left untouched
    files = {}
    for f in ("predictor.json", "lgbm.txt", "cnn.npz", "af_lgbm.txt"):
        committed = subprocess.run(["git", "show", f"{R5}:models/{f}"], cwd=ROOT, capture_output=True).stdout
        local = (ROOT / "models" / f).read_bytes()
        if not f.endswith(".npz"):
            committed, local = committed.replace(b"\r", b""), local.replace(b"\r", b"")
        files[f] = hashlib.sha256(committed).hexdigest() == hashlib.sha256(local).hexdigest()
    out["deployed_equals_round5_release"] = files
    (ROOT / "results" / "verify_r6.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    a = sys.argv[1:]
    dump(a[1]) if a[:1] == ["dump"] else compare(a[1], a[2]) if a[:1] == ["compare"] else main()
