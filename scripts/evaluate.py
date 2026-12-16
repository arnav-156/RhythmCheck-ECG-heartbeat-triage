"""Held-out evaluation on DS2 (22 unseen patients). Run once per finalist; nothing is tuned here.

Produces results/ds2_eval.json and figures in results/figures/.
Baselines B0 (all-normal), B1 (RR-only logistic regression) and B2 (de Chazal-style linear
model on RR + morphology) are fit on DS1 with the same class weighting.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from rhythmcheck import data, metrics, model as M
from rhythmcheck.pipeline import Predictor

FIG = Path("results/figures")


def boot_ci(y, p, rec, fn, n=1000, seed=0):
    """Record-level bootstrap: resample patients, not beats (beats within a patient are correlated)."""
    rng = np.random.default_rng(seed)
    recs = np.unique(rec)
    by = {r: np.where(rec == r)[0] for r in recs}
    vals = []
    for _ in range(n):
        idx = np.concatenate([by[r] for r in rng.choice(recs, len(recs))])
        v = fn(y[idx], p[idx])
        if np.isfinite(v):
            vals.append(v)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def summary(y, probs, rec, name):
    pred = probs.argmax(1)
    r = metrics.per_class(y, pred)
    se = lambda c: (lambda yy, pp: np.mean(pp.argmax(1)[yy == c] == c) if (yy == c).any() else np.nan)
    r["ci95"] = {"S_se": boot_ci(y, probs, rec, se(1)), "V_se": boot_ci(y, probs, rec, se(2)),
                 "macro_f1_NSV": boot_ci(y, probs, rec, lambda yy, pp: metrics.per_class(yy, pp.argmax(1))["macro_f1_NSV"], n=300)}
    r["ece"] = metrics.ece(probs, y)
    r["per_record"] = {int(k): {"n": int((rec == k).sum()),
                               "S": [int((y[rec == k] == 1).sum()), int(((y == 1) & (pred == 1) & (rec == k)).sum())],
                               "V": [int((y[rec == k] == 2).sum()), int(((y == 2) & (pred == 2) & (rec == k)).sum())]}
                       for k in np.unique(rec)}
    print(f"{name:28s} S Se {r['S']['se']:.3f} +P {r['S']['ppv']:.3f} | V Se {r['V']['se']:.3f} "
          f"+P {r['V']['ppv']:.3f} | macroF1 {r['macro_f1_NSV']:.3f} | acc {r['accuracy']:.3f} | ECE {r['ece']:.3f}")
    return r


def plot_confusion(m, title, path):
    m = np.asarray(m)
    norm = m / np.maximum(m.sum(1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(4.6, 4))
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(5):
        for j in range(5):
            ax.text(j, i, f"{m[i, j]}\n{norm[i, j]:.0%}", ha="center", va="center", fontsize=7,
                    color="white" if norm[i, j] > 0.5 else "black")
    ax.set_xticks(range(5), data.CLASSES); ax.set_yticks(range(5), data.CLASSES)
    ax.set_xlabel("predicted"); ax.set_ylabel("reference"); ax.set_title(title, fontsize=9)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def plot_reliability(rows_raw, rows_cal, path):
    fig, ax = plt.subplots(figsize=(4.2, 4))
    ax.plot([0, 1], [0, 1], "k--", lw=1)
    for rows, lab in [(rows_raw, "before temperature"), (rows_cal, "after temperature")]:
        ax.plot([r["conf"] for r in rows], [r["acc"] for r in rows], "o-", label=lab)
    ax.set_xlabel("mean confidence"); ax.set_ylabel("accuracy"); ax.legend(fontsize=8)
    ax.set_title("Reliability on DS2 (unseen patients)", fontsize=9)
    fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    d = np.load("data/cache/beats.npz")
    tr, te = np.isin(d["rec"], data.DS1), np.isin(d["rec"], data.DS2)
    assert not set(d["rec"][tr]) & set(d["rec"][te])
    Xtr, ytr = d["feat"][tr], d["y"][tr]
    Xte, Wte, yte, rte = d["feat"][te], d["wave"][te], d["y"][te], d["rec"][te]
    out = {"n_test_beats": int(te.sum()), "test_class_counts": np.bincount(yte, minlength=5).tolist()}

    maj = np.zeros((len(yte), 5)); maj[:, 0] = 1
    out["B0_all_normal"] = summary(yte, maj, rte, "B0 all-normal")
    for name, fs in [("B1_lr_rr", "rr"), ("B2_lr_rr_morph", "rr_morph")]:
        m = M.fit_lr(Xtr[:, M.FEATURE_SETS[fs]], ytr, 1.0)
        out[name] = summary(yte, M.proba(m, Xte[:, M.FEATURE_SETS[fs]]), rte, name)

    pred = Predictor.load("models")
    T = pred.T
    pred.T = 1.0
    raw = pred.predict_proba(Wte, Xte)
    pred.T = T
    cal = M.apply_temperature(raw, T)
    out["model"] = summary(yte, cal, rte, f"model ({pred.kind})")
    out["model"]["ece_before_temperature"] = metrics.ece(raw, yte)
    out["model"]["temperature"] = T
    out["model"]["reliability_before"] = metrics.reliability(raw, yte)
    out["model"]["reliability_after"] = metrics.reliability(cal, yte)

    # end-to-end: our own detector's beats (matched to reference within 150 ms)
    e2 = np.isin(d["e2e_rec"], data.DS2)
    pe = pred.predict_proba(d["e2e_wave"][e2], d["e2e_feat"][e2])
    out["model_end_to_end"] = summary(d["e2e_y"][e2], pe, d["e2e_rec"][e2], "model end-to-end")
    ds = d["det_stats"]
    ds = ds[np.isin(ds[:, 0], data.DS2)]
    out["detector_DS2"] = {"se": float(ds[:, 3].sum() / ds[:, 1].sum()),
                           "ppv": float(ds[:, 3].sum() / ds[:, 2].sum()),
                           "ref_beats": int(ds[:, 1].sum()), "detected": int(ds[:, 2].sum())}

    # triage: review flag = predicted abnormal OR confidence < tau
    flag = (cal.argmax(1) != 0) | (cal.max(1) < pred.tau)
    abn = np.isin(yte, [1, 2, 3])
    out["triage"] = {"tau": pred.tau, "capture_abnormal": float(flag[abn].mean()),
                     "capture_S": float(flag[yte == 1].mean()), "capture_V": float(flag[yte == 2].mean()),
                     "review_fraction": float(flag.mean()),
                     "curve": [{"tau": t, "capture": float(((cal.argmax(1) != 0) | (cal.max(1) < t))[abn].mean()),
                                "review_fraction": float(((cal.argmax(1) != 0) | (cal.max(1) < t)).mean())}
                               for t in np.round(np.arange(0.3, 1.0, 0.02), 2).tolist()]}
    print("triage:", {k: v for k, v in out["triage"].items() if k != "curve"})
    print("detector:", out["detector_DS2"])

    plot_confusion(out["model"]["confusion"], f"{pred.kind} on DS2 (reference beats)", FIG / "confusion_model.png")
    plot_confusion(out["B2_lr_rr_morph"]["confusion"], "B2 linear baseline on DS2", FIG / "confusion_b2.png")
    plot_reliability(out["model"]["reliability_before"], out["model"]["reliability_after"], FIG / "reliability.png")
    c = out["triage"]["curve"]
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    ax.plot([r["review_fraction"] for r in c], [r["capture"] for r in c], "o-", ms=3)
    ax.axhline(0.9, ls="--", c="grey", lw=1)
    ax.set_xlabel("fraction of beats sent to human review"); ax.set_ylabel("abnormal beats caught")
    ax.set_title("Triage trade-off on DS2 (varying tau)", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG / "triage_curve.png", dpi=130); plt.close(fig)
    Path("results/ds2_eval.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
