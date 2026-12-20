"""Round-8 development rule D1-D9 and the pick (ROUND8_PROTOCOL.md section 6), from results/r8/dev_*.json and the natural
stretches. D10 (speed, memory) is in results/r8/engineering.json. Writes results/r8/selection.json.
Usage: python -m scripts.select_r8"""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np

from rhythmcheck import validity as Q
from rhythmcheck.evalr7 import cluster_bootstrap as boot
from scripts.cells_r8 import NATURAL

RES, C8 = Path("results/r8"), Path("data/cache/r8")
NAMES = ("G1", "G2", "G3_0", "G3_1", "G3_2")


def natural(cfg, model=None):
    """Share of listed dead / low-voltage time marked invalid, pooled and per record; and of all other AFDB time."""
    out, oth = {}, [0, 0]
    for lab in NATURAL:
        n = [0, 0]
        for rec, iv in NATURAL[lab].items():
            d = np.load(C8 / ("cells_long.npz" if rec == "14149" else "cells_afdb.npz")); m = d["rec"] == int(rec)
            G, ref = Q.relative(d["F"][m]); t = d["t"][m]
            i = np.any([(t >= a) & (t < b) for a, b in iv], 0)
            st = Q.decide(G, ref is not None, cfg, model) > 0
            out[f"{lab}_{rec}"] = float(st[i].mean()); n[0] += int(st[i].sum()); n[1] += int(i.sum())
        out[lab] = n[0] / n[1]
    d = np.load(C8 / "cells_afdb.npz")
    for rec in np.unique(d["rec"]):
        m = d["rec"] == rec; G, ref = Q.relative(d["F"][m]); st = Q.decide(G, ref is not None, cfg, model) > 0
        out[f"afdb_all_{rec:05d}"] = float(st.mean())
    return out


def main():
    R = {}
    has_long = (RES / "dev_long.json").exists()  # may be absent (protocol section 10): LONG criteria are then "not run" and cannot pass
    for p in ("core", "injected", "nh", *(("long",) if has_long else ())):
        R.update(json.loads((RES / f"dev_{p}.json").read_text()))
    def col(st, n, *keys):
        st = (st,) if isinstance(st, str) else st
        pats = sorted({k.split("|")[1] for k in R if k.split("|")[0] in st})
        g = lambda p, k: sum(R[f"{s}|{p}"][n][k] for s in st if f"{s}|{p}" in R)
        return [np.array([g(p, k) for p in pats], float) for k in keys]
    rate = lambda st, n, a, b="hours": (lambda x, y: float(x.sum() / y.sum()) if y.sum() else None)(*col(st, n, a, b))
    fit = json.loads((RES / "fit.json").read_text())
    kinds = [k for k in dict.fromkeys(k.split("|")[0] for k in R) if k.startswith(("off_", "rail", "whole"))]
    out = {"injected": {k: {n: {"V_h": rate(k, n, "V_shown"), "confN_h": rate(k, n, "conf_N"), "invalid": float(np.divide(*[v.sum() for v in col(k, n, "invalid_s", "hours")]) / 3600)} for n in ("S2", *NAMES)} for k in kinds}}
    strata = {"CORE": "CORE", "LONG": "LONG", "NH_clean": "NH_clean", "NH_N1": "NH_N1", "NH_N2": "NH_N2", "NH_clean+N1": ("NH_clean", "NH_N1"), "NH": ("NH_clean", "NH_N1", "NH_N2")}
    if not has_long:
        del strata["LONG"]
    out["strata"], LG = {}, ("LONG",) if has_long else ()
    for s, st in strata.items():
        out["strata"][s] = {}
        for n in ("S2", *NAMES):
            tv, rv, a, b, h = col(st, n, "true_V", "ref_V", "fV_on_N", "fV_on_extra", "hours"); tv0, rv0 = col(st, "S2", "true_V", "ref_V")
            vs, vs0, t0 = col(st, n, "V_shown")[0], col(st, "S2", "V_shown")[0], tv0
            o = {"V_recall": float(tv.sum() / rv.sum()), "V_recall_diff": boot(tv, rv, (tv0, rv0)), "V_captured": rate(st, n, "cap_V", "ref_V"),
                 "N_lost": rate(st, n, "lost_N", "ref_N"), "V_lost": rate(st, n, "lost_V", "ref_V"), "S_lost": rate(st, n, "lost_S", "ref_S"),
                 "S_recall": rate(st, n, "true_S", "ref_S"), "flagged": rate(st, n, "flagged", "events"), "valid_time": 1 - float(col(st, n, "invalid_s")[0].sum() / h.sum() / 3600),
                 "nonV_label_V_h": float((vs - tv).sum() / h.sum()), "nonV_diff": boot(vs - tv, h, (vs0 - t0, h), alpha=0.025),
                 **{k + "_h": rate(st, n, k) for k in ("fV_on_N", "fV_on_S", "fV_on_F", "fV_on_Q", "fV_on_extra", "V_on_excluded")},
                 "patients_drop_gt_0.10": int(((rv >= 20) & ((tv0 - tv) / np.maximum(rv, 1) > 0.10)).sum())}
            out["strata"][s][n] = o
    S = out["strata"]
    def mean(names, f):
        return float(np.mean([f(n) for n in names]))
    for cand, names in {"G1": ("G1",), "G2": ("G2",), "G3": ("G3_0", "G3_1", "G3_2")}.items():
        m = lambda f: mean(names, f)
        nat = []
        for n in names:
            if cand == "G3":
                s = n[-1]; nat.append(natural({**fit["G1"]["cfg"], "theta": fit["G3"]["seeds"][s]["theta_full"]}, lgb.Booster(model_file=str(C8 / f"g3_{s}_full.txt"))))
            else:
                nat.append(natural(fit[cand]["cfg"]))
        out.setdefault("natural", {})[cand] = {k: float(np.mean([x[k] for x in nat])) for k in nat[0]}
        I = out["injected"]; D = {}
        ratio = lambda k, q: 0.0 if m(lambda n: I[k][n][q]) == 0 else (m(lambda n: I[k][n][q]) / I[k]["S2"][q] if I[k]["S2"][q] else float("inf"))
        pooled = {q: m(lambda n: sum(I[k][n][q] for k in kinds)) / sum(I[k]["S2"][q] for k in kinds) for q in ("V_h", "confN_h")}
        per = {f"{k}:{q}": ratio(k, q) for k in kinds for q in ("V_h", "confN_h")}
        D["D1"] = {"value": {"pooled": pooled, "worst_kind": max(per.items(), key=lambda x: x[1])}, "pass": max(pooled.values()) <= 0.10 and max(per.values()) <= 0.20}
        D["D2"] = {"value": out["natural"][cand]["dead"], "pass": out["natural"][cand]["dead"] >= 0.95}
        D["D3"] = {"value": out["natural"][cand]["low"], "pass": out["natural"][cand]["low"] <= 0.05}
        lost = {s: max(m(lambda n: S[s][n]["N_lost"]), m(lambda n: S[s][n]["V_lost"])) for s in ("CORE", *LG, "NH_clean", "NH_N1")}
        D["D4"] = {"value": lost, "pass": lost["CORE"] <= 0.005 and lost.get("LONG", 1) <= 0.005 and lost["NH_clean"] <= 0.01 and lost["NH_N1"] <= 0.03}
        q = {"NH_clean+N1_lo": m(lambda n: S["NH_clean+N1"][n]["V_recall_diff"]["lo"]), "CORE_lo": m(lambda n: S["CORE"][n]["V_recall_diff"]["lo"]), "LONG_est": m(lambda n: S["LONG"][n]["V_recall_diff"]["est"]) if has_long else float("nan")}
        D["D5"] = {"value": q, "pass": q["NH_clean+N1_lo"] >= -0.02 and q["CORE_lo"] >= -0.01 and q["LONG_est"] >= -0.005}
        c = {s: m(lambda n: S[s][n]["V_captured"]) - S[s]["S2"]["V_captured"] for s in ("CORE", *LG, "NH_clean", "NH_N1", "NH_N2")}
        D["D6"] = {"value": c, "pass": has_long and min(c.values()) >= -0.005}
        lv = float("nan")
        if has_long:
            dead_h = sum(R["LONGDEAD|14149"]["S2"]["hours"] for _ in (0,)); H = sum(v["S2"]["hours"] for k, v in R.items() if k.startswith("LONG|"))
            lv = m(lambda n: 1 - (sum(v[n]["invalid_s"] for k, v in R.items() if k.startswith("LONG|")) - R["LONGDEAD|14149"][n]["invalid_s"]) / 3600 / (H - dead_h))
        v = {"CORE": m(lambda n: S["CORE"][n]["valid_time"]), "LONG_outside_dead": lv, "NH_clean": m(lambda n: S["NH_clean"][n]["valid_time"])}
        D["D7"] = {"value": v, "pass": v["CORE"] >= 0.99 and lv >= 0.99 and v["NH_clean"] >= 0.98}
        d8 = m(lambda n: S["CORE"][n]["patients_drop_gt_0.10"] + (S["LONG"][n]["patients_drop_gt_0.10"] if has_long else 0) + S["NH_clean+N1"][n]["patients_drop_gt_0.10"])
        D["D8"] = {"value": d8, "pass": has_long and d8 <= 2}
        f = {s: m(lambda n: S[s][n]["flagged"]) - S[s]["S2"]["flagged"] for s in ("CORE", *LG, "NH")}
        D["D9"] = {"value": f, "pass": has_long and max(f.values()) <= 0.01}
        b = S["NH_N2"]["S2"]["nonV_label_V_h"]
        D["N2_gain"] = {"value": {"reduction": 1 - m(lambda n: S["NH_N2"][n]["nonV_label_V_h"]) / b, "hi": m(lambda n: S["NH_N2"][n]["nonV_diff"]["hi"])}}
        D["N2_gain"]["pass"] = D["N2_gain"]["value"]["reduction"] >= 0.30 and D["N2_gain"]["value"]["hi"] < 0
        D["all_D1_D9"] = all(D[f"D{i}"]["pass"] for i in range(1, 10))
        out.setdefault("rule", {})[cand] = D
    r = out["rule"]
    better = [c for c in ("G2", "G3") if r[c]["all_D1_D9"] and r[c]["N2_gain"]["pass"]]
    out["pick_subject_to_D10"] = max(better, key=lambda c: r[c]["N2_gain"]["value"]["reduction"]) if better else "G1" if r["G1"]["all_D1_D9"] else "S2"
    (RES / "selection.json").write_text(json.dumps(out, indent=1))
    for c, D in r.items():
        print("\n" + c)
        for k, v in D.items():
            print(" ", k, v if isinstance(v, bool) else ("PASS" if v["pass"] else "FAIL", json.dumps(v["value"], default=float)))
    print("\npick", out["pick_subject_to_D10"])


if __name__ == "__main__":
    main()
