"""Round-8 engineering checks, each in its own process: run time of 30 min, peak memory of 24 h, repeatability, bad inputs.
Usage: python -m scripts.engineering_r8 [gate]   -> results/r8/engineering[_gate].json ("gate": with the rejected gate G3)"""
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np


def part(name, gate):
    import psutil
    from rhythmcheck import validity
    from rhythmcheck.io import load_csv
    from rhythmcheck.pipeline import Predictor, analyze
    x, fs, _ = load_csv(Path("demo/mitdb_100.csv").read_bytes())
    P, g = Predictor.load("models"), validity.Gate.load("results/r8/gate_g3_rejected") if gate else None
    run = lambda y: analyze(y, fs, P, gate=g)
    if name in ("30min", "24h"):
        y = np.tile(x, 30 if name == "30min" else 1440); t = time.time(); n = len(run(y).beats); m = psutil.Process().memory_info()
        return {"beats": n, "seconds": round(time.time() - t, 2), "peak_GB": round(getattr(m, "peak_wset", m.rss) / 1e9, 3)}
    if name == "repeat":
        return {"identical_twice": bool(run(x).beats.equals(run(x).beats))}
    bad = {"all_nan": np.full(9000, np.nan), "zeros": np.zeros(9000), "one_sample": np.ones(1), "empty": np.zeros(0), "inf": np.r_[x[:4000], np.full(50, np.inf), x[4000:]], "huge": x * 1e9}
    o = {}
    for k, y in bad.items():
        try:
            o[k] = f"{len(run(y).beats)} beats"
        except Exception as e:
            o[k] = f"{type(e).__name__}: {e}"
    return o


if __name__ == "__main__":
    if sys.argv[1:2] == ["part"]:
        print(json.dumps(part(sys.argv[2], sys.argv[3] == "1")))
    else:
        gate = "gate" in sys.argv
        out = {n: json.loads(subprocess.run([sys.executable, "-W", "ignore", "-m", "scripts.engineering_r8", "part", n, str(int(gate))], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
               for n in ("30min", "repeat", "bad", "24h")}
        Path(f"results/r8/engineering{'_gate' if gate else ''}.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
