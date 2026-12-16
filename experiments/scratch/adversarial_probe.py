"""Phase 7 probes: how does the frozen pipeline react to realistic input corruptions?"""
import json
import numpy as np
from rhythmcheck.io import load_csv
from rhythmcheck.metrics import match_peaks
from rhythmcheck.pipeline import Predictor, analyze

pred = Predictor.load("models")
rng = np.random.default_rng(0)
out = {}
for rec in [100, 233, 210]:
    sig, fs, _ = load_csv(open(f"demo/mitdb_{rec}.csv", "rb").read())
    ref = json.load(open(f"demo/mitdb_{rec}.json"))
    rs, rl = np.array(ref["samples"]), ref["labels"]
    t = np.arange(len(sig)) / fs
    cases = {
        "clean": sig,
        "inverted_polarity": -sig,
        "mains_50Hz_0.3mV": sig + 0.3 * np.sin(2 * np.pi * 50 * t),
        "spikes_5x": sig + np.where(rng.random(len(sig)) < 0.001, 5.0, 0.0),
        "dropout_2s_flat": np.where((t > 20) & (t < 22), 0.0, sig),
        "white_noise_0.2mV": sig + rng.normal(0, 0.2, len(sig)),
        "x100_plus_offset": sig * 100 + 500,
    }
    for name, s in cases.items():
        a = analyze(s, fs, pred)
        b = a.beats
        ri, di = match_peaks(rs, b["sample"].to_numpy() if len(b) else np.array([]), 54)
        agree = float(np.mean([rl[i] == b["class"].iloc[j] for i, j in zip(ri, di)])) if len(ri) else 0.0
        v = [j for i, j in zip(ri, di) if rl[i] == "V"]
        out.setdefault(name, {})[rec] = {"det_se": round(len(ri) / len(rs), 3), "extra": int(len(b) - len(di)),
                                         "agree": round(agree, 3), "review": round(float(b.needs_review.mean()) if len(b) else 0, 3),
                                         "V_found": f"{int((b['class'].iloc[v] == 'V').sum()) if v else 0}/{len(v)}",
                                         "warnings": len(a.warnings)}
for k, v in out.items():
    print(f"{k:20s}", v)
json.dump(out, open("results/adversarial_probe.json", "w"), indent=1)
