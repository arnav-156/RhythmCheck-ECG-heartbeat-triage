"""Round-6 experiments (research/EXPERIMENT_PLAN_R6.md, frozen). Development data only.

Baseline S2 (deployed) and four single-change candidates, all LightGBM-only changes with the frozen round-2
C2 CNN as ensemble partner:
  A6_ldp   : + features.ldp_features (local-dispersion prematurity, 3 columns)
  B6_pslow : PDEV template from the slowest quarter of regular-timing beats (same 2 columns)
  C6_naug  : + one nstdb-noise-augmented copy of every CORE record (data/cache/core_naug.npz), labels kept
  D6_union : + CORE rows at app-detector positions (data/cache/core_detfid.npz)
Evaluation: CORE OOF on clean reference rows (GroupKFold by patient, seeds 0-2, rounds 2-5 folds), within-208
F, NH/LONG with full-CORE fits (reference and app-detector beats), NH quality strata, calibration extras,
per-patient recall. Results: results/r6/cv_r6.json; selection: results/r6/selection_r6.json.

Usage: python -m scripts.experiments_r6 run S2 A6_ldp ... | select | ablate A6_ldp
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from rhythmcheck import data, features as F, model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r3 as R3, experiments_r4 as R4
from scripts.calib_r3 import decision_ece
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r2 import strata
from scripts.experiments_r5 import agg, noise_strata
from scripts.r3_common import crossfit, fit_vector, folds_for

RES, OOF = Path("results/r6/cv_r6.json"), Path("results/oof_r6")
BASE = "S2"
SPECS = {  # pdev template rule, ldp columns, extra training rows
    "S2": {"pdev": "regular", "ldp": None, "rows": None},
    "A6_ldp": {"pdev": "regular", "ldp": [0, 1, 2], "rows": None},
    "B6_pslow": {"pdev": "slow", "ldp": None, "rows": None},
    "C6_naug": {"pdev": "regular", "ldp": None, "rows": "naug"},
    "D6_union": {"pdev": "regular", "ldp": None, "rows": "detfid"},
    # ablations of A6 (reported only; run only if A6 is accepted)
    "A6abl_no_z": {"pdev": "regular", "ldp": [1, 2], "rows": None},
    "A6abl_no_irr": {"pdev": "regular", "ldp": [0, 2], "rows": None},
    "A6abl_no_couplets": {"pdev": "regular", "ldp": [0, 1], "rows": None},
}


# ---------------- matrices ----------------
def blocks(spec, W, X, groups):
    """S2's PDEV (rule per spec) + optional LDP columns, computed per segment (record / strip)."""
    iP = F.FEATURE_NAMES.index("pre_local")
    nl = len(spec["ldp"] or [])
    out = np.zeros((len(X), 2 + nl), np.float32)
    for g in np.unique(groups):
        i = np.flatnonzero(groups == g)
        w = np.asarray(W[i], np.float32)
        out[i, :2] = F.pdev_features(w, X[i, iP], X[i, 0], spec["pdev"])
        if nl:
            out[i, 2:] = F.ldp_features(X[i, 0])[:, spec["ldp"]]
    return out


def lcols(width, nb):
    """B4 columns + ATR + the nb block columns appended after a matrix of `width` columns."""
    return R4.cols("B4_lgbm") + R4.BLOCKS["ATR"] + list(range(width, width + nb))


def core(spec):
    W, X, y, rec, rh = R4.build("ref")
    Xa = np.column_stack([X, blocks(spec, W, X, rec)])
    extra = None
    if spec["rows"]:
        We, Xe, ye, rece, _ = R4.build(spec["rows"])
        assert np.array_equal(ye, y) and np.array_equal(rece, rec), "extra rows must be 1:1 with CORE beats"
        extra = np.column_stack([Xe, blocks(spec, We, Xe, rece)])
        del We
    return W, X, Xa, extra, y, rec, rh


# ---------------- metrics ----------------
def calib_extras(pc, y):
    """Top-label ECE, Brier and log loss of displayed (cross-fitted vector-scaled) probabilities."""
    top = pc.argmax(1)
    onehot = np.eye(M.K)[y]
    return {"toplabel_ece": decision_ece(pc, top, y), "brier": float(((pc - onehot) ** 2).sum(1).mean()),
            "logloss": float(-np.log(np.clip(pc[np.arange(len(y)), y], 1e-12, 1)).mean())}


def patient_recall(pred, y, rec):
    out = {}
    for c, n in ((1, "S"), (2, "V")):
        out[n] = {int(r): float((pred[(rec == r) & (y == c)] == c).mean()) for r in np.unique(rec) if ((rec == r) & (y == c)).sum() >= 20}
    return out


def false_v_per_hour(pr_det, d):
    """LONG: V calls on detections that are not reference V (incl. unmatched extras) per recorded hour."""
    y = d["sym"].astype(int)
    det_y = np.full(len(pr_det), -1); det_y[d["match_det"]] = y[d["match_ref"]]
    hours = sum((d["ref_s"][d["unit"] == u].max() - d["ref_s"][d["unit"] == u].min()) / data.FS / 3600 for u in np.unique(d["unit"]))
    return float(((pr_det == 2) & (det_y != 2)).sum() / hours)


# ---------------- run ----------------
def run(name):
    spec, t0 = SPECS[name], time.time()
    pred = Predictor.load("models")
    W, X, Xa, Xe, y, rec, rh = core(spec)
    st, _ = strata(y, rec, rh)
    cnn = R3.load_oof(R4.CNN_OOF)
    nb = Xa.shape[1] - X.shape[1]
    c = lcols(X.shape[1], nb)
    Xtr = Xa if Xe is None else np.vstack([Xa, Xe])
    ytr = y if Xe is None else np.concatenate([y, y])
    rtr = rec if Xe is None else np.concatenate([rec, rec])
    OOF.mkdir(parents=True, exist_ok=True)
    fE = OOF / f"E_{name}.npy"
    if fE.exists():
        Ec = np.load(fE)
    else:
        probs = []
        for seed in range(3):
            f = folds_for(seed, X, y, rec)
            fold_of = {int(r): int(f[rec == r][0]) for r in np.unique(rec)}
            ftr = np.array([fold_of[int(r)] for r in rtr])
            p = np.zeros((len(y), M.K))
            for k in range(5):
                b = M.fit_lgbm(Xtr[ftr != k][:, c], ytr[ftr != k], 1.0, seed)
                p[f == k] = M.proba(b, Xa[f == k][:, c])
            probs.append(p)
            print(name, "seed", seed, round(time.time() - t0), "s", flush=True)
        Ec = (np.stack(probs).astype(np.float32) + cnn) / 2
        np.save(fE, Ec)
    per_seed = []
    for s in range(3):
        f = folds_for(s, X, y, rec)
        row = R4.core_eval(y, Ec[s], f, rec, st)
        pc = crossfit(Ec[s], y, f, fit_vector)
        row.update(calib_extras(pc, y))
        per_seed.append(row)
    ex = {"cols": len(c), "train_rows": int(len(ytr)),
          "patient_recall": patient_recall(Ec.mean(0).argmax(1), y, rec)}
    # within-208 F (C3)
    i208 = np.where(rec == 208)[0]; half = i208[len(i208) // 2]
    first = (np.arange(len(y)) < half)
    tr_ref = (rec != 208) | first
    te = (rec == 208) & ~first
    tr = tr_ref if Xe is None else np.concatenate([tr_ref, tr_ref])
    cn = np.load(R4.OOF / "f208_cnn_ref.npy")
    fs = []
    for s in range(3):
        pp = (M.proba(M.fit_lgbm(Xtr[tr][:, c], ytr[tr], 1.0, s), Xa[te][:, c]) + cn[s]) / 2
        fs.append(float(((pp.argmax(1) == 3) & (y[te] == 3)).sum() / max(1, (y[te] == 3).sum())))
    ex["F_se_within208"] = [float(np.mean(fs)), float(np.std(fs))]
    # NH / LONG: full-CORE fits, deployed C2 CNN, vector scaling from this candidate's CORE OOF
    vec = fit_vector(Ec.mean(0), y)
    boosters = [M.fit_lgbm(Xtr[:, c], ytr, 1.0, s) for s in range(3)]
    del Xtr, W
    for db in ("nh", "long"):
        d = load_ext(db)
        Xr, cr = R4._ext_inputs(db, "ref", pred, pred.cnn)
        Xd, cd = R4._ext_inputs(db, "det", pred, pred.cnn)
        gr = d["unit"].astype(np.int64) * 10**9 + d["strip"]
        gd = d["det_unit"].astype(np.int64) * 10**9 + d["det_strip"]
        ce = lcols(Xr.shape[1], nb)
        Xr = np.column_stack([Xr, blocks(spec, d["ref_wave"], d["ref_feat"], gr)])
        Xd = np.column_stack([Xd, blocks(spec, d["det_wave"], d["det_feat"], gd)])
        ps, dets = [], []
        for b in boosters:
            er, ed = (M.proba(b, Xr[:, ce]) + cr) / 2, (M.proba(b, Xd[:, ce]) + cd) / 2
            ps.append(R4.ext_metrics(db, er.argmax(1), vec(er), ed.argmax(1), d))
            dets.append(ed.argmax(1))
        ex.update(agg(ps, db))
        if db == "nh":
            ex.update(noise_strata(np.stack(dets), d))
        else:
            fv = [false_v_per_hour(p, d) for p in dets]
            ex["long_e2e_falseV_per_h"] = [float(np.mean(fv)), float(np.std(fv))]
    ex["seconds"] = round(time.time() - t0, 1)
    RES.parent.mkdir(parents=True, exist_ok=True)
    R4.RES = RES
    R4.record(name, per_seed, ex)


# ---------------- frozen rule ----------------
def rule(name, R):
    flat = lambda e: {k: v[0] for k, v in e.items() if isinstance(v, list) and v and not isinstance(v[0], (list, dict))}
    b, c = flat(R[BASE]), flat(R[name])
    ge = lambda k, d: c[k] >= b[k] + d - 1e-12
    le = lambda k, d: c[k] <= b[k] + d + 1e-12
    drops = {}
    for n in ("S", "V"):
        pb, pc_ = R[BASE]["patient_recall"][n], R[name]["patient_recall"][n]
        drops[n] = sum(1 for r in pb if r in pc_ and pc_[r] < pb[r] - 0.10)
    C = {
        "C1": all(ge(k, -0.01) for k in ("ds1_V_se", "svdb_V_se", "long_ref_V_se")) and all(ge(k, -0.03) for k in ("ds1_V_ppv", "svdb_V_ppv")),
        "C2": all(ge(k, -0.02) for k in ("ds1_S_se", "svdb_S_se", "ds1_S_ppv", "svdb_S_ppv")),
        "C3": ge("F_se", -0.02) and c["F_se_within208"] >= 0.85,
        "C4": c["decision_ece"] <= 0.03 and c["decision_ece_ds1"] <= 0.05 and c["decision_ece_svdb"] <= 0.05
              and le("classwise_ece", 0.01) and le("toplabel_ece", 0.01),
        "C5": le("nh_af_false_S", 0.01) and le("af_S_false_rate", 0.02),
        "C7": all(ge(k, -0.02) for k in ("nh_e2e_S_ppv", "long_e2e_S_ppv", "nh_e2e_V_se", "long_e2e_V_se")),
        "C8": le("patients_V_lt_0.5", 1),
        "C9": le("review_cap90", 0.02),
        "C10": drops["S"] <= 3 and drops["V"] <= 3,
    }
    ok = c["score"] >= b["score"] - 0.005
    mv = lambda d: np.mean([d[k] for k in ("ds1_V_se", "svdb_V_se", "long_ref_V_se")])
    A = {
        "1_score": c["score"] >= b["score"] + 0.005 and all(x > z for x, z in zip(R[name]["per_seed_score"], R[BASE]["per_seed_score"])),
        "2_af": le("nh_af_false_S", -0.03) and le("af_S_false_rate", 0.0) and ge("ds1_S_se", -0.01) and ge("svdb_S_se", -0.01) and ok,
        "3_V_recall": mv(c) >= mv(b) + 0.02 and ok,
        "4_highS": ge("highS_S_se", 0.05) and ok,
        "5_noise": ge("nhq_all_V_ppv", 0.02) and all(ge(f"nhq_{q}_V_se", -0.02) for q in ("clean", "N1", "N2")) and le("review_cap90", 0.03) and ok,
        "7_fiducial": (c["nh_e2e_V_se"] + c["long_e2e_V_se"]) / 2 >= (b["nh_e2e_V_se"] + b["long_e2e_V_se"]) / 2 + 0.02
                      and ge("nh_e2e_V_ppv", -0.02) and ge("long_e2e_V_ppv", -0.02) and ok,
    }
    keys = ("score", "ds1_S_se", "svdb_S_se", "ds1_S_ppv", "svdb_S_ppv", "highS_S_se", "ds1_V_se", "svdb_V_se", "long_ref_V_se",
            "ds1_V_ppv", "svdb_V_ppv", "F_se", "F_se_within208", "af_S_false_rate", "nh_af_false_S", "nh_e2e_V_se", "nh_e2e_V_ppv",
            "long_e2e_V_se", "long_e2e_V_ppv", "nh_e2e_S_ppv", "long_e2e_S_ppv", "nhq_all_V_ppv", "nhq_clean_V_se", "nhq_N1_V_se",
            "nhq_N2_V_se", "long_e2e_falseV_per_h", "decision_ece", "classwise_ece", "toplabel_ece", "brier", "logloss",
            "review_cap90", "patients_V_lt_0.5")
    fails = sorted(k for k, v in C.items() if not v)
    return {"constraints": C, "failed": fails, "acceptance": A, "accepted": not fails and any(A.values()),
            "patient_drops_gt_0.10": drops,
            "base_cand_delta": {k: [round(b[k], 4), round(c[k], 4), round(c[k] - b[k], 4)] for k in keys if k in b and k in c}}


def select(names):
    R = json.loads(RES.read_text())
    out = {n: rule(n, R) for n in (names or [k for k in R if k != BASE])}
    Path("results/r6/selection_r6.json").write_text(json.dumps(out, indent=1, default=bool))
    for n, r in out.items():
        print(n, "ACCEPTED" if r["accepted"] else "rejected", "failed:", r["failed"],
              "options:", [k for k, v in r["acceptance"].items() if v], "patient drops:", r["patient_drops_gt_0.10"])


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "run":
        for n in args:
            run(n)
    elif cmd == "select":
        select(args)
