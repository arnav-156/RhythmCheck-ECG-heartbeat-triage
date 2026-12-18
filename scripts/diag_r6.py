"""Round-6 mechanism diagnostics (development data only; Observe step before the experiment plan is frozen).

D-A  Track A: can local-dispersion prematurity (features.ldp_features) separate true S outside AF (CORE)
     from AF-conducted N (CORE AF + NH AF strips) better than the existing prematurity features?
D-B  Track B: is the S2 PDEV template contaminated by S beats in high-S records, and does the slow-quarter
     rule (pdev_features ref="slow") remove that contamination?
Writes results/r6/diag_r6.json. Usage: python -m scripts.diag_r6
"""
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from rhythmcheck import features as F
from scripts import experiments_r3 as R3
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r2 import strata

OUT = Path("results/r6/diag_r6.json")


def per_group(fn, x, g):
    out = None
    for u in np.unique(g):
        i = np.flatnonzero(g == u)
        v = fn(x[i])
        out = np.zeros((len(x), v.shape[1]), np.float32) if out is None else out
        out[i] = v
    return out


def main():
    W, X, y, rec, rh = R3.build()
    st, hi = strata(y, rec, rh)
    af_core = st["af"]
    ldp = per_group(F.ldp_features, X[:, 0], rec)
    nh = load_ext("nh")
    g = nh["unit"].astype(np.int64) * 10**9 + nh["strip"]
    ldp_nh = per_group(F.ldp_features, nh["ref_feat"][:, 0], g)
    ynh = nh["sym"].astype(int)
    pos = (y == 1) & ~af_core                                     # true S outside AF (CORE)
    neg_core, neg_nh = (y == 0) & af_core, (ynh == 0) & nh["af"] & (nh["qual"] <= 1)
    res = {"D-A": {"n_S_outside_AF": int(pos.sum()), "n_AF_N_core": int(neg_core.sum()), "n_AF_N_nh": int(neg_nh.sum())}}
    feats = {"pre_local": (X[:, 4], nh["ref_feat"][:, 4], -1), "pre_q75": (X[:, F.FEATURE_NAMES.index("pre_q75")],
             nh["ref_feat"][:, F.FEATURE_NAMES.index("pre_q75")], -1),
             "rr_irreg": (X[:, F.FEATURE_NAMES.index("rr_irreg")], nh["ref_feat"][:, F.FEATURE_NAMES.index("rr_irreg")], -1),
             "ldp_z": (ldp[:, 0], ldp_nh[:, 0], 1), "ldp_irr_filt": (ldp[:, 1], ldp_nh[:, 1], -1),
             "ldp_couplets": (ldp[:, 2], ldp_nh[:, 2], 1)}
    for name, (a, b, sign) in feats.items():
        s = np.concatenate([a[pos], a[neg_core], b[neg_nh]]) * sign
        lab = np.concatenate([np.ones(pos.sum()), np.zeros(neg_core.sum() + neg_nh.sum())])
        res["D-A"][f"auc_{name}"] = round(float(roc_auc_score(lab, s)), 4)
    # D-B: template pool contamination
    iP = F.FEATURE_NAMES.index("pre_local")
    highS = np.array(hi)
    rows = []
    for r in np.unique(rec):
        i = rec == r
        pl, rr, yy = X[i, iP], X[i, 0], y[i]
        reg = (pl >= 0.95) & (pl <= 1.05)
        slow = reg & (rr >= np.quantile(rr[reg], 0.75)) if reg.sum() >= 5 else reg
        rows.append({"rec": int(r), "highS": bool(r in highS), "S_frac_record": float((yy == 1).mean()),
                     "S_frac_template_regular": float((yy[reg] == 1).mean()) if reg.any() else None,
                     "S_frac_template_slow": float((yy[slow] == 1).mean()) if slow.any() else None})
    hs = [r for r in rows if r["highS"]]
    res["D-B"] = {"highS_records": [r["rec"] for r in hs],
                  "mean_S_frac_template_regular_highS": float(np.mean([r["S_frac_template_regular"] for r in hs])) if hs else None,
                  "mean_S_frac_template_slow_highS": float(np.mean([r["S_frac_template_slow"] for r in hs])) if hs else None,
                  "records_template_regular_S_gt_0.2": [r["rec"] for r in rows if (r["S_frac_template_regular"] or 0) > 0.2],
                  "records_template_slow_S_gt_0.2": [r["rec"] for r in rows if (r["S_frac_template_slow"] or 0) > 0.2],
                  "per_record": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: (v if k == "D-A" else {kk: vv for kk, vv in v.items() if kk != "per_record"}) for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
