"""Round-5 independent checks of the exported model (constraint C6 and robustness). Development data only.
Writes results/verify_r5.json. Usage: python -m scripts.verify_r5 [ram24h]

- latency: 30-min record (demo mitdb_100 tiled) through the app's analyze() <= 10 s
- ram24h : 24-h synthetic record in a fresh process; peak working set <= 2 GB
- corrupted inputs: NaN run, flat line, spikes, 3-s record, constant offset -> no crash, valid output
- determinism: two analyze() runs give identical results
- archive: models/round3 byte-identical to the round-3 files committed at f6fdc5a
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def _sig():
    from rhythmcheck.io import load_csv
    sig, fs, _ = load_csv((ROOT / "demo" / "mitdb_100.csv").read_bytes())
    return sig, fs


def ram24h():
    import psutil
    from rhythmcheck.pipeline import Predictor, analyze
    sig, fs = _sig()
    long = np.tile(sig, 24 * 60)  # 24 h
    t = time.time()
    b = analyze(long, fs, Predictor.load(ROOT / "models")).beats
    mi = psutil.Process().memory_info()
    print(json.dumps({"beats": len(b), "seconds": round(time.time() - t, 1),
                      "peak_GB": round(getattr(mi, "peak_wset", mi.rss) / 1e9, 3)}))


def main(path=None):
    from rhythmcheck.pipeline import Predictor, analyze
    out = {}
    pred = Predictor.load(ROOT / "models")
    sig, fs = _sig()
    long = np.tile(sig, 30)
    t = time.time()
    b = analyze(long, fs, pred).beats
    out["latency_30min_s"] = round(time.time() - t, 2)
    out["latency_ok"] = out["latency_30min_s"] <= 10
    b2 = analyze(long, fs, pred).beats
    out["deterministic"] = bool(b.equals(b2))
    bad = {}
    n = len(sig)
    cases = {"nan_run": np.where((np.arange(n) > n // 3) & (np.arange(n) < n // 3 + 2000), np.nan, sig),
             "flat": np.zeros(n), "spikes": sig + (np.arange(n) % 997 == 0) * 50.0,
             "short_3s": sig[: int(3 * fs)], "offset": sig + 1000.0}
    for k, s in cases.items():
        try:
            a = analyze(np.asarray(s, np.float32), fs, pred)
            p = a.beats[[c for c in a.beats.columns if c.startswith("p_") and c != "p_af"]].to_numpy() if len(a.beats) else np.ones((1, 5)) / 5
            bad[k] = {"ok": bool(np.isfinite(p).all() and np.allclose(p.sum(1), 1, atol=1e-5)), "beats": len(a.beats),
                      "warnings": len(a.warnings)}
        except Exception as e:  # recorded, not hidden
            bad[k] = {"ok": False, "error": repr(e)}
    out["corrupted_inputs"] = bad
    arch = {}
    for f in ("predictor.json", "lgbm.txt", "cnn.npz", "af_lgbm.txt"):
        committed = subprocess.run(["git", "show", f"f6fdc5a:models/{f}"], cwd=ROOT, capture_output=True).stdout
        local = (ROOT / "models/round3" / f).read_bytes()
        if not f.endswith(".npz"):  # text: compare without CR (Windows autocrlf checkout)
            committed, local = committed.replace(b"\r", b""), local.replace(b"\r", b"")
        arch[f] = hashlib.sha256(committed).hexdigest() == hashlib.sha256(local).hexdigest()
    out["round3_archive_identical"] = arch
    r = subprocess.run([sys.executable, "-W", "ignore", "-m", "scripts.verify_r5", "ram24h"], cwd=ROOT, capture_output=True, text=True)
    out["ram24h"] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"error": r.stderr[-500:]}
    out["ram_ok"] = out["ram24h"].get("peak_GB", 99) <= 2.0
    Path(path or ROOT / "results" / "verify_r5.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    ram24h() if sys.argv[1:] == ["ram24h"] else main()
