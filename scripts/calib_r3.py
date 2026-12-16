"""Round-3 Track D (calibration / ensemble weighting) on the round-2 dev OOF arrays.

Experiments (project_memory/ROUND3_PROTOCOL.md):
  B   mean(R6, C2) -> global T                    (round-2 deployed recipe)
  D1  per-member T -> mean
  D1b per-member T -> mean -> global T
  D2  mean -> vector scaling
  D3  per-source T (diagnostic only, not deployable)
  D4  per-member T -> weighted mean, w_LGBM chosen inside folds (nested on the other folds' OOF)
All calibrators are cross-fitted by fold. Also leave-source-out (LSO) ECE: calibrator fit on one
source's OOF, applied to the other.

Usage: python -m scripts.calib_r3
"""
import numpy as np

from rhythmcheck import metrics
from scripts.experiments_r2 import load_pool, strata
from scripts.r3_common import aggregate, crossfit, fit_temp, fit_vector, folds_for, full_summary, save, show

A, B_ = "R6_lgbm_allrhythmaf_pool", "C2_cnn_rhythmaf_pool"
WEIGHTS = [0.5, 0.6, 0.7, 0.8, 1.0]


def lso(p, y, st, fitter):
    """Leave-source-out ECE: mean of (fit DS1 -> eval svdb, fit svdb -> eval DS1)."""
    a, b = st["ds1"], st["svdb"]
    return float(np.mean([metrics.ece(fitter(p[a], y[a])(p[b]), y[b]), metrics.ece(fitter(p[b], y[b])(p[a]), y[a])]))


def score_of(p, y, m, st):
    pred = p.argmax(1)
    return np.mean([metrics.per_class(y[m & st[s]], pred[m & st[s]])["macro_f1_NSV"] for s in ("ds1", "svdb")])


def main():
    _, X, y, rec, rh = load_pool()
    st, _ = strata(y, rec, rh)
    PA, PB = np.load(f"results/oof_r2/{A}.npy"), np.load(f"results/oof_r2/{B_}.npy")
    rows = {k: [] for k in ["B", "D1", "D1b", "D2", "D3_diag", "D4"]}
    extra = {k: [] for k in rows}
    chosen_w = []
    for seed in range(3):
        f = folds_for(seed, X, y, rec)
        pa, pb = PA[seed], PB[seed]
        mean = (pa + pb) / 2
        ca, cb = crossfit(pa, y, f, fit_temp), crossfit(pb, y, f, fit_temp)
        d1 = (ca + cb) / 2
        cands = {"B": crossfit(mean, y, f, fit_temp), "D1": d1, "D1b": crossfit(d1, y, f, fit_temp),
                 "D2": crossfit(mean, y, f, fit_vector)}
        # D3: per-source temperature (oracle source knowledge; diagnostic)
        d3 = np.empty_like(mean)
        for s in ("ds1", "svdb"):
            m = st[s]
            d3[m] = crossfit(mean[m], y[m], f[m], fit_temp)
        cands["D3_diag"] = d3
        # D4: weight chosen per outer fold on the other folds (by score), members per-member calibrated
        d4, ws = np.empty_like(mean), []
        for k in range(5):
            other = f != k
            w = max(WEIGHTS, key=lambda w: score_of(w * ca + (1 - w) * cb, y, other, st))
            ws.append(w)
            d4[f == k] = (w * ca + (1 - w) * cb)[f == k]
        cands["D4"] = d4
        chosen_w.append(ws)
        for name, p in cands.items():
            rows[name].append(full_summary(y, p, mean, f, rec, st))
        extra["B"].append(lso(mean, y, st, fit_temp))
        extra["D2"].append(lso(mean, y, st, fit_vector))
        extra["D1"].append(np.mean([metrics.ece((fit_temp(pa[st[s]], y[st[s]])(pa[st[o]]) +
                                                 fit_temp(pb[st[s]], y[st[s]])(pb[st[o]])) / 2, y[st[o]])
                                    for s, o in (("ds1", "svdb"), ("svdb", "ds1"))]))
    for name, r in rows.items():
        agg = aggregate(r)
        ex = {"experiment": name, "track": "D"}
        if extra[name]:
            agg["lso_ece"] = [float(np.mean(extra[name])), float(np.std(extra[name]))]
        if name == "D4":
            ex["chosen_weights"] = chosen_w
        save(name, agg, ex)
        show(name, agg)
        if "lso_ece" in agg:
            print("   leave-source-out ECE", round(agg["lso_ece"][0], 4))
    print("D4 chosen w_LGBM per seed x fold:", chosen_w)


if __name__ == "__main__" and "--d5" not in __import__("sys").argv:
    main()


def decision_ece(p_cal, pred, y, n_bins=15):
    """ECE of the shown confidence p_cal[pred] for the decided class."""
    conf = p_cal[np.arange(len(y)), pred]
    correct = pred == y
    e, bins = 0.0, np.linspace(0, 1, n_bins + 1)
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(e)


def review_at_capture(conf, pred, y, target=0.90):
    ab = np.isin(y, [1, 2, 3])
    for tau in np.round(np.arange(0.0, 1.0001, 0.01), 2):
        flag = (pred != 0) | (conf < tau)
        if flag[ab].mean() >= target:
            return float(tau), float(flag.mean()), float(flag[ab].mean())
    return 1.0, 1.0, 1.0


def d5():
    _, X, y, rec, rh = load_pool()
    st, _ = strata(y, rec, rh)
    PA, PB = np.load(f"results/oof_r2/{A}.npy"), np.load(f"results/oof_r2/{B_}.npy")
    res = {k: [] for k in ["B_T", "D5_vector_display"]}
    for seed in range(3):
        f = folds_for(seed, X, y, rec)
        mean = (PA[seed] + PB[seed]) / 2
        pred = mean.argmax(1)
        for name, pc in [("B_T", crossfit(mean, y, f, fit_temp)), ("D5_vector_display", crossfit(mean, y, f, fit_vector))]:
            conf = pc[np.arange(len(y)), pred]
            tau, rev, cap = review_at_capture(conf, pred, y)
            res[name].append({"decision_ece": decision_ece(pc, pred, y),
                              "decision_ece_ds1": decision_ece(pc[st["ds1"]], pred[st["ds1"]], y[st["ds1"]]),
                              "decision_ece_svdb": decision_ece(pc[st["svdb"]], pred[st["svdb"]], y[st["svdb"]]),
                              "tau_cap90": tau, "review_cap90": rev, "capture": cap})
    for name, r in res.items():
        agg = {k: [float(np.mean([x[k] for x in r])), float(np.std([x[k] for x in r]))] for k in r[0]}
        save(name, agg, {"experiment": name, "track": "D"})
        print(name, {k: round(v[0], 4) for k, v in agg.items()})


if __name__ == "__main__" and "--d5" in __import__("sys").argv:
    d5()
