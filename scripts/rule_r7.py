"""Round-7 frozen selection rule (research/EXPERIMENT_PLAN_R7.md). Reads results/r7/*.json; changes nothing else.
Usage: python -m scripts.rule_r7"""
import json

import numpy as np

from rhythmcheck import evalr7 as E
from scripts.audit_r7 import RES
from scripts.experiments_r7 import FALSE, G, pooled

ld = lambda n: json.loads((RES / f"{n}.json").read_text())
SEEDS = (0, 1, 2)


def mean_rows(cand, tag):
    """Seed-mean per-patient counts, so that bootstraps act on patients only."""
    R = [cand[f"{tag}_{s}"]["rows"] for s in SEEDS]
    return {k: {f: float(np.mean([r[k][f] for r in R])) for f in R[0][k] if all(isinstance(r[k][f], (int, float)) for r in R)} for k in R[0]}  # NOT_MEASURABLE rates are never averaged


def drops(rows, base, num, den):
    """Patients with >= 20 reference beats whose recall falls by more than 0.10."""
    a = {}
    for k in rows:
        u = a.setdefault(k.split("|")[1], np.zeros(3)); u += [rows[k][num], base[k][num], base[k][den]]
    return sum(1 for c, b, n in a.values() if n >= 20 and c / n < b / n - 0.10)


def common(nh, lo, bnh, blo, ece, bece):
    sh = lambda r, b, p: pooled(r, p, G("flagged"), G("events"))["est"] - pooled(b, p, G("flagged"), G("events"))["est"]
    return {"P1_workload": [sh(nh, bnh, "NH_") <= 0.01 and sh(lo, blo, "LONG") <= 0.01, [sh(nh, bnh, "NH_"), sh(lo, blo, "LONG")]],
            "P2_calibration": [all(E.require(ece[d], "ECE") <= bece[d] + 0.005 for d in ece), {d: [ece[d], bece[d]] for d in ece}]}


def track_a(name, pre):
    c, v = ld(name), ld("validator")
    nh, lo, bnh, blo = mean_rows(c, f"{pre}_nh"), mean_rows(c, f"{pre}_long"), c["S2_nh"]["rows"], c["S2_long"]["rows"]
    d = lambda r, b, p, n, m, a=0.05: pooled(r, p, n, m, b, a)
    fv, fb = d(nh, bnh, "NH_", FALSE, G("hours"), 0.025), pooled(bnh, "NH_", FALSE, G("hours"))["est"]
    vr = d(nh, bnh, "NH_", G("true_V"), G("ref_V")); vl = d(lo, blo, "LONG", G("true_V"), G("ref_V"))
    stra = {s: d(nh, bnh, s, G("true_V"), G("ref_V")) for s in ("NH_clean", "NH_N1", "NH_N2")}
    cap = {p: d(r, b, p, G("V_flagged"), G("ref_V"))["est"] for r, b, p in ((nh, bnh, "NH_"), (lo, blo, "LONG"))}
    se = {f"{p}_{k}": d(r, b, p, G(f"{k}_det"), G(f"{k}_ref"))["est"] for r, b, p in ((nh, bnh, "NH_clean"), (lo, blo, "LONG")) for k in "NV"}
    prec = {p: d(r, b, p, G("true_V"), lambda x: x["true_V"] + FALSE(x))["est"] for r, b, p in ((nh, bnh, "NH_"), (lo, blo, "LONG"))}
    th = pre[0]
    syn = {q: float(np.mean([v["seeds"][str(s)][f"snr_{q}"]["D" if th == "D" else "A"]["V_kept"] for s in SEEDS])) for q in ("99", "12", "6", "0")}
    lf = d(lo, blo, "LONG", FALSE, G("hours"))
    ece = {db: float(np.mean([c[f"{pre}_{db}_{s}"]["summary"]["decision_ece"] for s in SEEDS])) for db in ("nh", "long")}
    R = {"A1_falseV_NH": [fv["est"] <= -0.2 * fb and fv["hi"] < 0, {"baseline": fb, "diff": fv, "relative": fv["est"] / fb}],
         "A2_falseV_LONG": [lf["est"] <= 0, lf],
         "A3_V_recall": [vr["lo"] >= -0.02 and vl["est"] >= -0.01, {"NH": vr, "LONG": vl}],
         "A4_V_recall_strata": [all(s["est"] >= -0.02 for s in stra.values()), stra],
         "A5_V_capture": [all(x >= -0.005 for x in cap.values()), cap],
         "A6_missed": [se["LONG_N"] >= -0.002 and se["LONG_V"] >= -0.002 and se["NH_clean_N"] >= -0.005 and se["NH_clean_V"] >= -0.005, se],
         "A7_synthetic_V_kept": [all(x >= 0.97 for x in syn.values()), syn],
         "A8_V_precision": [all(x >= 0 for x in prec.values()), prec],
         "P3_patients_V": [drops(nh, bnh, "true_V", "ref_V") + drops(lo, blo, "true_V", "ref_V") <= 3, [drops(nh, bnh, "true_V", "ref_V"), drops(lo, blo, "true_V", "ref_V")]],
         **common(nh, lo, bnh, blo, ece, {db: c[f"S2_{db}"]["summary"]["decision_ece"] for db in ("nh", "long")})}
    return R, -fv["est"] / fb


def ratio_diff(c, b, pats, alpha=0.05):
    f = lambda o, i: [o[p][i] for p in pats]
    return E.cluster_bootstrap(f(c, 0), f(c, 1), (f(b, 0), f(b, 1)), alpha=alpha)


def track_b(name):
    c, b = ld(name), ld("B7_S2")
    sub = lambda o, k: {p: v[k] for p, v in o["afdb"].items()}
    near, al = (ratio_diff(sub(c, k), sub(b, k), list(c["afdb"]), a) for k, a in (("AF_near", 0.025), ("AF_all", 0.05)))
    nh, lo, bnh, blo = mean_rows(c, "nh"), mean_rows(c, "long"), mean_rows(b, "nh"), mean_rows(b, "long")
    naf = pooled(nh, "NH_", G("af_falseS"), G("af_N"), bnh)
    C, B = ({k: v[0] for k, v in o["core"].items()} for o in (c, b))
    s = ratio_diff(c["S_nonAF"], b["S_nonAF"], list(c["S_nonAF"]))
    per = {db: ratio_diff(c["S_nonAF"], b["S_nonAF"], [p for p in c["S_nonAF"] if (int(p) < 300) == (db == "ds1")])["est"] for db in ("ds1", "svdb")}
    dr = {k: sum(1 for p in b["patient_recall"][k] if c["patient_recall"][k][p] < b["patient_recall"][k][p] - 0.10) for k in "SV"}
    ece = {db: float(np.mean([c[f"{db}_{q}"]["summary"]["decision_ece"] for q in SEEDS])) for db in ("nh", "long")}
    bece = {db: float(np.mean([b[f"{db}_{q}"]["summary"]["decision_ece"] for q in SEEDS])) for db in ("nh", "long")}
    ge = lambda k, m: C[k] >= B[k] + m
    core = {k: [C[k], B[k]] for k in ("ds1_V_se", "svdb_V_se", "ds1_V_ppv", "svdb_V_ppv", "ds1_S_se", "svdb_S_se", "ds1_S_ppv", "svdb_S_ppv", "F_se", "patients_V_lt_0.5", "highS_S_se", "af_S_false_rate", "decision_ece", "score")}
    R = {"B1_near_boundary": [near["est"] <= -0.05 and near["hi"] < 0, near],
         "B2_AF_false_S_all": [al["est"] < 0 and naf["est"] < 0 and C["af_S_false_rate"] <= B["af_S_false_rate"] + 0.02, {"AFDB": al, "NH": naf}],
         "B3_S_recall_nonAF": [s["lo"] >= -0.03 and all(x >= -0.01 for x in per.values()), {"pooled": s, **per}],
         "B4_round6_constraints": [ge("ds1_V_se", -0.01) and ge("svdb_V_se", -0.01) and ge("ds1_V_ppv", -0.03) and ge("svdb_V_ppv", -0.03)
                                   and ge("ds1_S_ppv", -0.02) and ge("svdb_S_ppv", -0.02) and ge("F_se", -0.02) and c["F_within208"] >= 0.85
                                   and C["patients_V_lt_0.5"] <= B["patients_V_lt_0.5"] + 1, {**core, "F_within208": c["F_within208"]}],
         "B5_highS": [ge("highS_S_se", -0.02), [C["highS_S_se"], B["highS_S_se"]]],
         "P3_patients": [dr["S"] <= 3 and dr["V"] <= 3, dr],
         **common(nh, lo, bnh, blo, ece, bece)}
    R["P2_calibration"][0] = bool(R["P2_calibration"][0] and C["decision_ece"] <= 0.03)
    return R, -near["est"]


def main():
    out, best = {}, {}
    for tr, names in (("A", (("A7_flag", "A7"), ("D7_gate", "D7"))), ("B", (("B7_side", None), ("B7_past", None)))):
        for n, pre in names:
            R, gain = track_a(n, pre) if tr == "A" else track_b(n)
            ok = all(bool(v[0]) for v in R.values())
            out[n] = {"passed_development_rules": ok, "failed": [k for k, v in R.items() if not v[0]], "primary_gain": gain, "rules": R}
            if ok and gain > best.get(tr, (0, None))[0]:
                best[tr] = (gain, n)
            print(n, "PASS" if ok else "FAIL", out[n]["failed"], "primary gain", round(gain, 4))
    both = "A" in best and "B" in best
    out["decision"] = {"track_winners": {k: v[1] for k, v in best.items()}, "combination_required": both,
                       "pick": "run the combination" if both else "S2", "P4_runtime": "checked in verification, only for a pick that replaces S2"}
    (RES / "selection_r7.json").write_text(json.dumps(out, indent=1, default=float))
    print(out["decision"])


if __name__ == "__main__":
    main()
