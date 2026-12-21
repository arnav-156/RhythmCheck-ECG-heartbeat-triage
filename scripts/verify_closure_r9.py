"""Round 9 (closure) identity checks. No training, no benchmark, no threshold: only hashes of existing files and outputs.
Usage: python -m scripts.verify_closure_r9  -> prints JSON; exits 1 if a check fails.
Expected values were recorded in round 8 (benchmarks/r8_pick.json, project_memory/RELEASE_STATUS.md)."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp
from rhythmcheck.io import load_csv
from rhythmcheck.pipeline import Predictor, analyze

S2 = "5b28f2a"  # commit that made S2 the deployed model (round 5)
# Demos, each plain, with gaps and with a flat part. Full output (17 digits) depends on library versions: probabilities
# differ by < 1e-7 between numpy 2.3.4 / scipy 1.16.3 / lightgbm 4.6.0 (round-8 reference) and 2.5.5 / 1.18.1 / 4.7.0.
# Decisions (beat positions, class, review flag, reason) must be identical everywhere.
DEMO = (1532, "8bb91709ce02a5fcaf41d6504c3d54af42edc3c163bfd3922fd4455d61e1d435")
DECISIONS = "b3b3a47a666c29410238dd38616ee50ec869e5393ad4d84337a3cef2eb2e1444"
DS1 = (51676, "2c01c79b0ded7d790e0569ef82e0a38e276a9ae2a1f20e5a272ece3997a31a83")  # detector positions on the 22 DS1 records


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def demo_hash():
    P, h, d, n = Predictor.load("models"), hashlib.sha256(), hashlib.sha256(), 0
    for p in sorted(Path("demo").glob("*.csv")):
        x, fs, _ = load_csv(p.read_bytes())
        for y in (x, np.where(np.arange(len(x)) // 1000 % 7 == 3, np.nan, x), np.r_[x[:8000], np.zeros(8000), x[8000:]]):
            b = analyze(y, fs, P).beats
            n += len(b)
            h.update(b.to_csv(index=False, float_format="%.17g").encode())
            d.update(b[["sample", "class", "needs_review", "reason"]].to_csv(index=False).encode())
    return n, h.hexdigest(), d.hexdigest()


def main():
    pick = json.loads(Path("benchmarks/r8_pick.json").read_text())["sha256"]
    out = {"model_sha256": {k: sha(k) for k in pick}}
    out["models_equal_round8_record"] = all(out["model_sha256"][k] == v for k, v in pick.items())
    out["models_unchanged_since_" + S2] = subprocess.run(["git", "diff", "--quiet", S2, "--", *pick]).returncode == 0
    cfg = json.loads(Path("models/predictor.json").read_text())
    out["predictor"] = {k: cfg[k] for k in ("kind", "feature_set", "T", "tau", "use_af", "ctx", "blocks")} | {"round": cfg["meta"]["round"]}
    app = Path("app.py").read_text(encoding="utf-8")
    out["app_loads_models_dir"] = 'Predictor.load(ROOT / "models")' in app
    out["app_passes_no_validity_gate"] = not re.search(r"import[^\n]*validity|validity\.", app) and not re.search(r"analyze\([^)]*\bgate=", app)
    out["no_gate_file_in_models"] = not Path("models/validity.json").exists()
    out["archives"] = {d: sha(f"models/{d}/predictor.json")[:12] for d in ("round1", "round2", "round3")}
    import lightgbm, scipy
    n, h, d = demo_hash()
    out["demo_output"] = {"beats": n, "decisions_sha256": d, "decisions_equal_to_round8": n == DEMO[0] and d == DECISIONS,
                          "full_sha256": h, "full_equal_to_round8_reference_env": (n, h) == DEMO,
                          "libraries": {"numpy": np.__version__, "scipy": scipy.__version__, "lightgbm": lightgbm.__version__}}
    out["demo_output_repeatable"] = demo_hash() == (n, h, d)
    if Path("data/mitdb").exists():
        h, n = hashlib.sha256(), 0
        for r in data.DS1:
            x, fs, *_ = data.load_record(r)
            d = dsp.detect_beats(dsp.preprocess(x, fs))
            h.update(d.tobytes())
            n += len(d)
        out["ds1_detections"] = {"beats": n, "sha256": h.hexdigest(), "equal_to_round8": (n, h.hexdigest()) == DS1}
    else:
        out["ds1_detections"] = "not measurable: data/mitdb not downloaded"
    print(json.dumps(out, indent=1))
    flags = [v for k, v in out.items() if isinstance(v, bool)] + [out["demo_output"]["decisions_equal_to_round8"]]
    if isinstance(out["ds1_detections"], dict):
        flags.append(out["ds1_detections"]["equal_to_round8"])
    sys.exit(0 if all(flags) else 1)


if __name__ == "__main__":
    main()
