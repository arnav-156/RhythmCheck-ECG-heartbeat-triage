"""Round-5 experiments (project_memory/ROUND5_PROTOCOL.md). Development data only.

Candidates that add NH (Noise Holter DB) rows to the LightGBM training set:
  AF3_afonly : NH N and V beats from "A. Fib." strips only (Clean + N1)
  AF3b_w     : AF3 with NH rows down-weighted so total NH weight = 25 % of CORE N weight
  N3_noiseQ  : NH N1/N2 unmatched detections (noise extras) added as class Q
All keep the B4 LightGBM configuration and the deployed C2 CNN (never trained on NH).

For every candidate, everything the frozen rule needs:
  CORE  : patient-grouped OOF (round-2/3/4 folds, seeds 0-2); NH subjects in 5 groups, fold k trains on
          CORE folds != k and NH groups != k (so NH predictions are out of fold too)
  NH    : reference-beat and end-to-end OOF -> AF false-S, V, e2e, decision-ECE
  LONG  : fit on all CORE + all added NH rows (seeds 0-2) -> ref and e2e
  F208  : within-208 temporal F check (constraint C3) with the NH rows added
Results: results/cv_r5.json (round-4 B4 entries copied as the baseline).

Usage: python -m scripts.experiments_r5 cv AF3_afonly [...] | baseline
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.model_selection import GroupKFold

from rhythmcheck import model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r3 as R3, experiments_r4 as R4
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r2 import strata
from scripts.r3_common import fit_vector, folds_for

RES, OOF = Path("results/cv_r5.json"), Path("results/oof_r5")
R4.RES = RES  # R4.record writes here
BASE = "B4_lgbm"
CANDIDATES = {"AF3_afonly": ("af", None), "AF3b_w": ("af", 0.25), "N3_noiseQ": ("noiseQ", None)}


def nh_rows(kind):
    """Added NH training rows: (X, y, unit) for reference ('af') or detection ('noiseQ') positions."""
    d = load_ext("nh")
    if kind == "af":
        X, _ = R4._ext_inputs("nh", "ref", None, None)
        y = d["sym"].astype(int)
        keep = (d["qual"] <= 1) & np.isin(y, [0, 2]) & d["af"]
        return X[keep], y[keep], d["unit"][keep]
    X, _ = R4._ext_inputs("nh", "det", None, None)
    extra = np.ones(len(d["det_s"]), bool); extra[d["match_det"]] = False
    sq = dict(zip(d["strip"], d["qual"]))
    noisy = np.array([sq.get(s, -1) in (1, 2) for s in d["det_strip"]])
    keep = extra & noisy
    return X[keep], np.full(int(keep.sum()), 4), d["det_unit"][keep]


def fit(Xa, ya, Xb, yb, c, seed, w_frac=None):
    """B4 LightGBM on CORE rows (a) + NH rows (b). w_frac: total NH weight as a fraction of CORE N weight."""
    import lightgbm as lgb
    X, y = np.vstack([Xa[:, c], Xb[:, c]]), np.concatenate([ya, yb])
    cw = M.class_weights(y, 1.0)
    w = cw[y].astype(np.float64)
    if w_frac is not None and len(yb):
        nb = np.arange(len(ya), len(y))
        core_n = w[:len(ya)][ya == 0].sum()
        w[nb] *= w_frac * core_n / w[nb].sum()
    m = lgb.LGBMClassifier(objective="multiclass", num_class=M.K, learning_rate=0.05, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.7, random_state=seed, verbose=-1, num_leaves=15, min_child_samples=50,
                           n_estimators=400, reg_lambda=1.0)
    return m.fit(X, y, sample_weight=w)


def agg(rows, prefix):
    out = {}
    for mode in ("ref", "e2e"):
        for k in rows[0][mode]:
            out[f"{prefix}_{mode}_{k}"] = [float(np.mean([r[mode][k] for r in rows])), float(np.std([r[mode][k] for r in rows]))]
    for k in ("decision_ece", "false_S_rate_N", "af_false_S", "units_V_lt_0.5", "af_N_beats"):
        if rows[0][k] is not None:
            out[f"{prefix}_{k}"] = [float(np.mean([r[k] for r in rows])), float(np.std([r[k] for r in rows]))]
    return out


def noise_strata(pr_dets, d=None):
    """End-to-end NH metrics per expert quality stratum (0 Clean, 1 N1, 2 N2), as round-4 P1; every app
    detection counts (unmatched detections are noise extras). pr_dets: (seeds, detections)."""
    d = d if d is not None else load_ext("nh")
    y = d["sym"].astype(int)
    det_y = np.full(pr_dets.shape[1], -1); det_y[d["match_det"]] = y[d["match_ref"]]
    sq = dict(zip(d["strip"], d["qual"]))
    q = np.array([sq.get(s, -1) for s in d["det_strip"]])
    out = {}
    for qc, nm in ((0, "clean"), (1, "N1"), (2, "N2"), ((0, 1, 2), "all")):
        m = np.isin(q, qc)
        rows = []
        for p in pr_dets:
            tp = int((m & (det_y == 2) & (p == 2)).sum())
            rows.append({"V_se": tp / max(1, int((m & (det_y == 2)).sum())), "V_ppv": tp / max(1, int((m & (p == 2)).sum())),
                         "false_V_extra": int((m & (det_y < 0) & (p == 2)).sum()), "S_calls_extra": int((m & (det_y < 0) & (p == 1)).sum()),
                         "Q_calls": int((m & (p == 4)).sum()), "flagged": float((m & (p != 0)).mean())})
        for k in rows[0]:
            out[f"nhq_{nm}_{k}"] = [float(np.mean([r[k] for r in rows])), float(np.std([r[k] for r in rows]))]
    return out


def cv(names):
    pred = Predictor.load("models")
    W, X, y, rec, rh = R4.build("ref")
    st, _ = strata(y, rec, rh)
    cnn = R3.load_oof(R4.CNN_OOF)
    c = R4.cols(BASE)
    dn = load_ext("nh")
    Xr, cr = R4._ext_inputs("nh", "ref", pred, pred.cnn)
    Xd, cd = R4._ext_inputs("nh", "det", pred, pred.cnn)
    OOF.mkdir(parents=True, exist_ok=True)
    for name in names:
        kind, w_frac = CANDIDATES[name]
        Xb, yb, ub = nh_rows(kind)
        print(name, "added NH rows", len(yb), np.bincount(yb, minlength=5).tolist(), flush=True)
        probs, nh_ps, det_preds = [], [], []
        for seed in range(3):
            f = folds_for(seed, X, y, rec)
            units = np.unique(dn["unit"])
            ufold = {}
            for k, (_, te) in enumerate(GroupKFold(5, shuffle=True, random_state=seed).split(units, groups=units)):
                ufold.update({int(u): k for u in units[te]})
            fb = np.array([ufold[int(u)] for u in ub])
            fr = np.array([ufold[int(u)] for u in dn["unit"]])
            fd = np.array([ufold[int(u)] for u in dn["det_unit"]])
            p, pr_, pd_ = np.zeros((len(y), M.K)), np.zeros((len(fr), M.K)), np.zeros((len(fd), M.K))
            for k in range(5):
                tr, te = f != k, f == k
                b = fit(X[tr], y[tr], Xb[fb != k], yb[fb != k], c, seed, w_frac)
                p[te] = M.proba(b, X[te][:, c])
                pr_[fr == k] = M.proba(b, Xr[fr == k][:, c])
                pd_[fd == k] = M.proba(b, Xd[fd == k][:, c])
            probs.append(p)
            vec = fit_vector((p + cnn[seed]) / 2, y)
            Er, Ed = (pr_ + cr) / 2, (pd_ + cd) / 2
            nh_ps.append(R4.ext_metrics("nh", Er.argmax(1), vec(Er), Ed.argmax(1), dn))
            det_preds.append(Ed.argmax(1).astype(np.int8))
            print(name, "seed", seed, "NH AF false-S", round(nh_ps[-1]["af_false_S"], 4), flush=True)
        P = np.stack(probs).astype(np.float32)
        np.save(OOF / f"{name}.npy", P)
        np.save(OOF / f"nhdet_{name}.npy", np.stack(det_preds))
        Ec = (P + cnn) / 2
        np.save(OOF / f"E_{name}.npy", Ec)
        per_seed = [R4.core_eval(y, Ec[s], folds_for(s, X, y, rec), rec, st) for s in range(3)]
        extra = agg(nh_ps, "nh")
        extra.update(noise_strata(np.stack(det_preds)))
        # LONG: deploy-like fits on all CORE + all added NH rows; display calibrator on CORE OOF ensemble
        vec = fit_vector(Ec.mean(0), y)
        dl = load_ext("long")
        Xlr, clr = R4._ext_inputs("long", "ref", pred, pred.cnn)
        Xld, cld = R4._ext_inputs("long", "det", pred, pred.cnn)
        long_ps = []
        for seed in range(3):
            b = fit(X, y, Xb, yb, c, seed, w_frac)
            er, ed = (M.proba(b, Xlr[:, c]) + clr) / 2, (M.proba(b, Xld[:, c]) + cld) / 2
            long_ps.append(R4.ext_metrics("long", er.argmax(1), vec(er), ed.argmax(1), dl))
        extra.update(agg(long_ps, "long"))
        # C3: within-208 temporal F check with the NH rows added
        i208 = np.where(rec == 208)[0]
        half = i208[len(i208) // 2]
        tr = (rec != 208) | (np.arange(len(y)) < half)
        te = (rec == 208) & (np.arange(len(y)) >= half)
        cn = np.load(R4.OOF / "f208_cnn_ref.npy")
        fs = []
        for s in range(3):
            pp = (M.proba(fit(X[tr], y[tr], Xb, yb, c, s, w_frac), X[te][:, c]) + cn[s]) / 2
            yt = y[te]
            fs.append(float(((pp.argmax(1) == 3) & (yt == 3)).sum() / max(1, (yt == 3).sum())))
        extra["F_se_within208"] = [float(np.mean(fs)), float(np.std(fs))]
        R4.record(name, per_seed, extra)
        print(name, {k: round(v[0], 4) for k, v in extra.items() if not k.endswith("_ppv") or "V" in k}, flush=True)


def _pdev_block(W, X, groups):
    from rhythmcheck import features as F
    iP = F.FEATURE_NAMES.index("pre_local")
    out = np.zeros((len(W), len(F.PDEV_NAMES)), np.float32)
    for g in np.unique(groups):
        i = np.flatnonzero(groups == g)
        out[i] = F.pdev_features(np.asarray(W[i], np.float32), X[i, iP])
    return out


def s2(args):
    """S2: B4 + ATR + PDEV blocks in the LightGBM (deployed C2 CNN unchanged). CORE CV, within-208 F,
    NH/LONG with deploy-like full fits."""
    ablate = bool(args) and args[0] == "pdev_only"  # ablation: PDEV without the ATR block
    name = "S2abl_pdev_only" if ablate else "S2_pdev"
    pred = Predictor.load("models")
    W, X, y, rec, rh = R4.build("ref")
    st, _ = strata(y, rec, rh)
    cnn = R3.load_oof(R4.CNN_OOF)
    Xa = np.column_stack([X, _pdev_block(W, X, rec)])
    pcols = lambda width: R4.cols(BASE) + ([] if ablate else R4.BLOCKS["ATR"]) + [width, width + 1]  # PDEV appended after each matrix
    c = pcols(X.shape[1])
    fE = OOF / f"E_{name}.npy"
    if fE.exists():
        Ec = np.load(fE)
    else:
        probs = []
        for seed in range(3):
            f, p = folds_for(seed, X, y, rec), np.zeros((len(y), M.K))
            for k in range(5):
                tr, te = f != k, f == k
                p[te] = M.proba(M.fit_lgbm(Xa[tr][:, c], y[tr], 1.0, seed), Xa[te][:, c])
            probs.append(p)
        Ec = (np.stack(probs).astype(np.float32) + cnn) / 2
        np.save(fE, Ec)
    per_seed = [R4.core_eval(y, Ec[s], folds_for(s, X, y, rec), rec, st) for s in range(3)]
    i208 = np.where(rec == 208)[0]; half = i208[len(i208) // 2]
    tr = (rec != 208) | (np.arange(len(y)) < half); te = (rec == 208) & (np.arange(len(y)) >= half)
    cn = np.load(R4.OOF / "f208_cnn_ref.npy")
    fs = []
    for s in range(3):
        pp = (M.proba(M.fit_lgbm(Xa[tr][:, c], y[tr], 1.0, s), Xa[te][:, c]) + cn[s]) / 2
        fs.append(float(((pp.argmax(1) == 3) & (y[te] == 3)).sum() / max(1, (y[te] == 3).sum())))
    extra = {"F_se_within208": [float(np.mean(fs)), float(np.std(fs))]}
    vec = fit_vector(Ec.mean(0), y)
    boosters = [M.fit_lgbm(Xa[:, c], y, 1.0, s) for s in range(3)]
    for db in ("nh", "long"):
        d = load_ext(db)
        Xr, cr = R4._ext_inputs(db, "ref", pred, pred.cnn)
        Xd, cd = R4._ext_inputs(db, "det", pred, pred.cnn)
        gr = d["unit"].astype(np.int64) * 10**9 + d["strip"]; gd = d["det_unit"].astype(np.int64) * 10**9 + d["det_strip"]
        ce = pcols(Xr.shape[1])
        assert Xd.shape[1] == Xr.shape[1] and max(R4.BLOCKS["ATR"]) < Xr.shape[1]
        Xr = np.column_stack([Xr, _pdev_block(d["ref_wave"], Xr, gr)]); Xd = np.column_stack([Xd, _pdev_block(d["det_wave"], Xd, gd)])
        ps = []
        for b in boosters:
            er, ed = (M.proba(b, Xr[:, ce]) + cr) / 2, (M.proba(b, Xd[:, ce]) + cd) / 2
            ps.append(R4.ext_metrics(db, er.argmax(1), vec(er), ed.argmax(1), d))
        extra.update(agg(ps, db))
    R4.record(name, per_seed, extra)


def _cnn_probs(db, mode, cnn, tag, X, pred):
    f = OOF / f"ext_{db}_{mode}_cnn_{tag}.npy"
    if f.exists():
        return np.load(f)
    d = load_ext(db)
    Wk, uk, sk = ("ref_wave", "unit", "strip") if mode == "ref" else ("det_wave", "det_unit", "det_strip")
    ids = d[uk].astype(np.int64) * 10**9 + d[sk]
    pc = np.zeros((len(ids), M.K), np.float32)
    cc = M.FEATURE_SETS[pred.cnn_side]
    for u in np.unique(ids):
        i = np.flatnonzero(ids == u)
        pc[i] = cnn.predict_proba(d[Wk][i].astype(np.float32), X[i][:, cc])
    np.save(f, pc)
    return pc


def p3(_):
    """P3 (train where you serve): CORE CV on detector-fiducial windows (LightGBM + C2-architecture CNN
    retrained), within-208 F, then NH/LONG with deploy-like full fits. The served path (detector windows)
    is unchanged, so the e2e inputs are the standard caches; only the models change."""
    name, variant = "P3_detfid", "detfid"
    R4.CONFIGS[name] = ("all_rhythm_af", ["CTXrr"], variant, "train")
    R4.cv([name])
    R4.f208([name])
    pred = Predictor.load("models")
    W, X, y, rec, rh = R4.build(variant)
    cnn = R4.full_cnn(variant, W, X, y, pred)
    c = R4.cols(name)
    E = np.load(R4.OOF / f"E_{name}.npy")
    vec = fit_vector(E.mean(0), y)
    boosters = [M.fit_lgbm(X[:, c], y, 1.0, s) for s in range(3)]
    rows = {}
    for db in ("nh", "long"):
        d = load_ext(db)
        Xr, _ = R4._ext_inputs(db, "ref", pred, pred.cnn)
        Xd, _ = R4._ext_inputs(db, "det", pred, pred.cnn)
        cr, cd = _cnn_probs(db, "ref", cnn, name, Xr, pred), _cnn_probs(db, "det", cnn, name, Xd, pred)
        ps = []
        for b in boosters:
            er, ed = (M.proba(b, Xr[:, c]) + cr) / 2, (M.proba(b, Xd[:, c]) + cd) / 2
            ps.append(R4.ext_metrics(db, er.argmax(1), vec(er), ed.argmax(1), d))
        rows.update(agg(ps, db))
    allres = json.loads(RES.read_text())
    allres.setdefault(name, {}).update(rows)
    RES.write_text(json.dumps(allres, indent=1))
    print(name, {k: round(v[0], 4) for k, v in rows.items()}, flush=True)


def rule(name, allres=None):
    """The frozen round-5 selection rule (ROUND5_PROTOCOL.md) applied to results/cv_r5.json.
    C6 (serving) is checked separately by the verification step; recorded here as not evaluated."""
    R = allres or json.loads(RES.read_text())
    b, c = {k: v[0] for k, v in R[BASE].items() if isinstance(v, list) and v and not isinstance(v[0], list)}, \
           {k: v[0] for k, v in R[name].items() if isinstance(v, list) and v and not isinstance(v[0], list)}
    ge = lambda k, d: c[k] >= b[k] + d - 1e-12
    le = lambda k, d: c[k] <= b[k] + d + 1e-12
    C = {
        "C1": all(ge(k, -0.01) for k in ("ds1_V_se", "svdb_V_se", "long_ref_V_se")) and all(ge(k, -0.03) for k in ("ds1_V_ppv", "svdb_V_ppv")),
        "C2": all(ge(k, -0.02) for k in ("ds1_S_se", "svdb_S_se", "ds1_S_ppv", "svdb_S_ppv")),
        "C3": ge("F_se", -0.02) and c["F_se_within208"] >= 0.85,
        "C4": c["decision_ece"] <= 0.03 and c["decision_ece_ds1"] <= 0.05 and c["decision_ece_svdb"] <= 0.05 and le("classwise_ece", 0.01),
        "C5": le("nh_af_false_S", 0.01) and le("af_S_false_rate", 0.02),
        "C7": all(ge(k, -0.02) for k in ("nh_e2e_S_ppv", "long_e2e_S_ppv", "nh_e2e_V_se", "long_e2e_V_se")),
        "C8": le("patients_V_lt_0.5", 1),
    }
    ok_score = c["score"] >= b["score"] - 0.005
    mv = lambda d: np.mean([d[k] for k in ("ds1_V_se", "svdb_V_se", "long_ref_V_se")])
    A = {
        "1_score": c["score"] >= b["score"] + 0.005 and all(x > y for x, y in zip(R[name]["per_seed_score"], R[BASE]["per_seed_score"])),
        "2_nh_af_false_S": c["nh_af_false_S"] <= b["nh_af_false_S"] - 0.03 and ok_score,
        "3_V_recall": mv(c) >= mv(b) + 0.02 and ok_score,
        "4_highS": c["highS_S_se"] >= b["highS_S_se"] + 0.05 and ok_score,
        "5_e2e_V_ppv_noise": "nhq_all_V_ppv" in c and c["nhq_all_V_ppv"] >= b["nhq_all_V_ppv"] + 0.02 and le("review_cap90", 0.03),
        "7_fiducial": (c["nh_e2e_V_se"] + c["long_e2e_V_se"]) / 2 >= (b["nh_e2e_V_se"] + b["long_e2e_V_se"]) / 2 + 0.02
                      and ge("nh_e2e_V_ppv", -0.02) and ge("long_e2e_V_ppv", -0.02) and ok_score,
    }
    fails = {k: v for k, v in C.items() if not v}
    detail = {k: [round(b[k], 4), round(c[k], 4), round(c[k] - b[k], 4)] for k in
              ("score", "ds1_S_se", "svdb_S_se", "ds1_S_ppv", "svdb_S_ppv", "ds1_V_se", "svdb_V_se", "long_ref_V_se", "ds1_V_ppv",
               "svdb_V_ppv", "F_se", "F_se_within208", "decision_ece", "classwise_ece", "nh_af_false_S", "af_S_false_rate",
               "nh_e2e_V_se", "long_e2e_V_se", "nh_e2e_V_ppv", "long_e2e_V_ppv", "long_e2e_S_ppv", "highS_S_se",
               "patients_V_lt_0.5", "review_cap90", "nhq_all_V_ppv") if k in c and k in b}
    return {"constraints": C, "failed": sorted(fails), "acceptance": A, "accepted": not fails and any(A.values()),
            "base_cand_delta": detail}


def select(names):
    R = json.loads(RES.read_text())
    out = {n: rule(n, R) for n in (names or [k for k in R if k != BASE])}
    Path("results/selection_r5.json").write_text(json.dumps(out, indent=1, default=bool))
    for n, r in out.items():
        print(n, "ACCEPTED" if r["accepted"] else "rejected", "failed:", r["failed"], "options:", [k for k, v in r["acceptance"].items() if v])


def baseline_strata():
    """B4 (deployed) e2e per NH quality stratum, from the round-4 E0 attribution predictions."""
    z = np.load(R4.OOF / "e0_B4_nh.npz")
    allres = json.loads(RES.read_text())
    allres[BASE].update(noise_strata(z["pr_det"][None].astype(int)))
    RES.write_text(json.dumps(allres, indent=1))
    print({k: round(v[0], 4) for k, v in allres[BASE].items() if k.startswith("nhq_")})


def baseline():
    """Copy the round-4 B4 entry (same code, same folds) as the round-5 reference."""
    r4 = json.loads(Path("results/cv_r4.json").read_text())
    allres = json.loads(RES.read_text()) if RES.exists() else {}
    allres[BASE] = r4[BASE]
    RES.write_text(json.dumps(allres, indent=1))
    print("baseline copied:", {k: r4[BASE][k][0] for k in ("score", "nh_af_false_S", "long_e2e_V_se")})


if __name__ == "__main__":
    {"cv": cv, "p3": p3, "s2": s2, "baseline": lambda _: baseline(), "strata": lambda _: baseline_strata(), "select": select}[sys.argv[1]](sys.argv[2:])
