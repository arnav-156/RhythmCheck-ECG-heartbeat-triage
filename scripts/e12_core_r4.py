"""Round-4 E1/E2 on CORE (dev OOF of the round-3 model B4): AF-state reliability and V-miss anatomy.
Analysis only. Usage: python -m scripts.e12_core_r4"""
import json
from pathlib import Path

import numpy as np

from rhythmcheck import features as F
from scripts import experiments_r3 as R3

OOF = "E3_A2_lgbm_all_ctxrr+C2_cnn_rhythmaf_pool"


def auc(score, lab):
    o = np.argsort(score); r = np.empty(len(o)); r[o] = np.arange(1, len(o) + 1)
    n1 = lab.sum(); n0 = len(lab) - n1
    return float((r[lab].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None


def main():
    W, X, y, rec, rh = R3.build()
    P = R3.load_oof(OOF).mean(0); pr = P.argmax(1)
    paf = X[:, len(F.FEATURE_NAMES)]
    af = np.isin(rh, ["AFIB", "AFL"])
    out = {"n": int(len(y)), "af_beats": int(af.sum()), "af_records": sorted(int(r) for r in np.unique(rec[af]))}
    # E1: AF-state estimate reliability at beat level on CORE
    out["p_af_auc_beat"] = auc(paf, af)
    bins = [0, .1, .3, .5, .7, .9, 1.01]
    rows = []
    nonS = y != 1
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (paf >= lo) & (paf < hi)
        rows.append({"p_af": f"{lo}-{min(hi,1)}", "beats": int(m.sum()), "true_af_share": float(af[m].mean()) if m.any() else None,
                     "false_S_rate_nonS": float((pr[m & nonS] == 1).mean()) if (m & nonS).any() else None,
                     "S_beats": int((m & (y == 1)).sum()), "S_recall": float((pr[m & (y == 1)] == 1).mean()) if (m & (y == 1)).any() else None})
    out["by_p_af"] = rows
    out["af_false_S_by_record"] = {int(r): {"af_nonS": int((af & nonS & (rec == r)).sum()),
                                            "false_S": float((pr[af & nonS & (rec == r)] == 1).mean())}
                                   for r in np.unique(rec[af])}
    # E2: per-record V recall; V misses: what are they called, QRS width, template corr, RR prematurity
    fn = F.FEATURE_NAMES
    qrs = X[:, fn.index("qrs_width")] if "qrs_width" in fn else None
    tc = X[:, fn.index("tmpl_corr")]
    pv = []
    for r in np.unique(rec):
        i = (rec == r) & (y == 2)
        if i.sum() >= 10:
            pv.append({"rec": int(r), "V": int(i.sum()), "V_se": float((pr[i] == 2).mean()),
                       "called": np.bincount(pr[i], minlength=5).tolist(),
                       "tmpl_corr_missed_med": float(np.median(tc[i & (pr != 2)])) if (i & (pr != 2)).any() else None,
                       "tmpl_corr_hit_med": float(np.median(tc[i & (pr == 2)])) if (i & (pr == 2)).any() else None})
    out["per_record_V"] = sorted(pv, key=lambda d: d["V_se"])
    v = y == 2
    out["V_missed_called"] = np.bincount(pr[v & (pr != 2)], minlength=5).tolist()
    out["V_missed_share_in_low_recall_records"] = float(sum(d["V"] * (1 - d["V_se"]) for d in pv if d["V_se"] < 0.5) /
                                                        max(1, sum(d["V"] * (1 - d["V_se"]) for d in pv)))
    out["records_V_se_lt_0.5"] = [d["rec"] for d in pv if d["V_se"] < 0.5]
    for name in ("tmpl_corr",) + (("qrs_width",) if qrs is not None else ()):
        col = X[:, fn.index(name)]
        out[f"{name}_V_hit_vs_miss_vs_N"] = [float(np.median(col[v & (pr == 2)])), float(np.median(col[v & (pr != 2)])), float(np.median(col[y == 0]))]
    Path("results/e12_core_B4.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in out if k not in ("per_record_V", "af_false_S_by_record")}, indent=1))
    print("worst V records", out["per_record_V"][:8])
    print("AF false S by record", out["af_false_S_by_record"])


if __name__ == "__main__":
    main()
