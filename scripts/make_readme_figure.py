"""README figure: the deployed model S2 on two demo excerpts (unseen MIT-BIH DS2 patients), one where it works and one
where it fails. Inference only. Usage: python -m scripts.make_readme_figure -> results/figures/s2_demo_detection.png"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from rhythmcheck import data
from rhythmcheck.io import load_csv
from rhythmcheck.metrics import match_peaks
from rhythmcheck.pipeline import Predictor, analyze

COLORS = {"N": "#2b8a3e", "S": "#e67700", "V": "#c92a2a", "F": "#7048e8", "Q": "#495057"}
CASES = [(233, "frequent ventricular ectopic beats"), (232, "sustained supraventricular ectopic beats (known failure)")]


def main(span=12.0):
    P = Predictor.load("models")
    fig, axes = plt.subplots(len(CASES), 1, figsize=(12, 3.4 * len(CASES)))
    for ax, (rec, what) in zip(axes, CASES):
        x, fs, _ = load_csv(Path(f"demo/mitdb_{rec}.csv").read_bytes())
        ref = json.loads(Path(f"demo/mitdb_{rec}.json").read_text())
        a = analyze(x, fs, P)
        b, s = a.beats, a.signal
        rs = np.round(np.asarray(ref["samples"]) * data.FS / ref["fs"]).astype(int)
        ri, di = match_peaks(rs, b["sample"].to_numpy(), tol=int(0.15 * data.FS))
        agree = np.mean([ref["labels"][i] == b["class"].iloc[j] for i, j in zip(ri, di)])
        t = np.arange(len(s)) / data.FS
        w = t < span
        ax.plot(t[w], s[w], color="#333", lw=0.8)
        lo, hi = s[w].min(), s[w].max()
        for _, r in b[b.time_s < span].iterrows():
            ax.annotate(r["class"], (r.time_s, hi + 0.12 * (hi - lo)), ha="center", color=COLORS[r["class"]],
                        fontsize=11, fontweight="bold")
            if r.needs_review:
                ax.axvspan(r.time_s - 0.12, r.time_s + 0.12, color="#ffd43b", alpha=0.35, lw=0)
        for i, smp in enumerate(rs):
            if smp / data.FS < span:
                ax.annotate(ref["labels"][i], (smp / data.FS, lo - 0.25 * (hi - lo)), ha="center", fontsize=9, color="#868e96")
        ax.set_ylim(lo - 0.35 * (hi - lo), hi + 0.3 * (hi - lo))
        ax.set_xlim(0, span)
        ax.set_yticks([])
        ax.set_xlabel("seconds")
        ax.set_title(f"MIT-BIH record {rec}: {what}. Agreement with the cardiologist over the 60-s excerpt: {agree:.0%}",
                     fontsize=10, loc="left")
    fig.suptitle("RhythmCheck S2 on patients it never saw. Bold above: model class. Grey below: cardiologist label. "
                 "Yellow: sent to human review", fontsize=11, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig("results/figures/s2_demo_detection.png", dpi=110)


if __name__ == "__main__":
    main()
