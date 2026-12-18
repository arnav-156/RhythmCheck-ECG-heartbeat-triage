"""Round-4 development experiments (project_memory/ROUND4_PROTOCOL.md). No locked benchmark is read.

CORE (DS1 + svdb): GroupKFold(5, shuffle, seeds 0-2) by patient, the folds of rounds 2-3. A candidate is
a LightGBM column spec; its ensemble partner is the unchanged round-2 CNN C2 (OOF reused), as deployed.
NH / LONG (external to CORE): the candidate LightGBM fitted on all 100 CORE patients (seeds 0-2) + the
deployed C2 CNN, scored per upload (NH strip / LONG record) on reference beats and app-detector beats.

Usage:
  python -m scripts.experiments_r4 cv NAME [...]        # CORE CV + ensemble with C2, writes cv_r4.json
  python -m scripts.experiments_r4 ext NAME [...]       # NH / LONG validation of the full-CORE fit
  python -m scripts.experiments_r4 cmp CAND PARENT      # selection-rule check
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from rhythmcheck import features as F, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r3 as R3
from scripts.calib_r3 import decision_ece, review_at_capture
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r2 import strata
from scripts.r3_common import classwise_ece, crossfit, fit_vector, folds_for

OOF, RES = Path("results/oof_r4"), Path("results/cv_r4.json")
NBASE = R3.NX + R3.NP + len(F.CTX_NAMES)  # columns of the round-3 development matrix
NA, NR2, NE = len(F.ATR_NAMES), len(F.REC2_NAMES), len(F.EPI_NAMES)
BLOCKS = dict(R3.BLOCKS, ATR=list(range(NBASE, NBASE + NA)), REC2=list(range(NBASE + NA, NBASE + NA + NR2)),
              EPI=list(range(NBASE + NA + NR2, NBASE + NA + NR2 + NE)))
CNN_OOF = "C2_cnn_rhythmaf_pool"
# name: (round-2 feature set, blocks, beat alignment, CNN partner)
#   alignment "ref" = reference beats refined +-50 ms (rounds 1-3); "align" = dsp.align_beats (P2)
#   CNN "C2" = round-2 C2 OOF reused; "train" = C2 architecture retrained on this alignment
CONFIGS = {
    "B4_lgbm": ("all_rhythm_af", ["CTXrr"], "ref", "C2"),          # = round-3 A2b (baseline component)
    "AF1_lgbm_atr": ("all_rhythm_af", ["CTXrr", "ATR"], "ref", "C2"),
    "P2_align": ("all_rhythm_af", ["CTXrr"], "align", "train"),
    "V1_lgbm_rec2": ("all_rhythm_af", ["CTXrr", "REC2"], "ref", "C2"),
    "S1_lgbm_epi": ("all_rhythm_af", ["CTXrr", "EPI"], "ref", "C2"),
}
# AF2: also trained on NH (Clean + N1 strips, N and V beats only; amendment A-NH), subject-grouped CV over NH
NH_TRAIN = {"AF2_nh": "B4_lgbm"}


def cols(name):
    fs, blocks = CONFIGS[name][:2]
    return list(M.FEATURE_SETS[fs]) + [c for b in blocks for c in BLOCKS[b]]


def extra_blocks(W, feat):
    """Round-4 blocks of one segment (beat order) from its windows and extract() features."""
    return np.column_stack([F.atrial_features(W), F.rec2_features(W, feat[:, 4]), F.episode_features(feat[:, 0])])


def build(variant="ref"):
    if variant == "ref":
        W, X, y, rec, rh = R3.build()
    else:  # P2: aligned re-extraction (scripts/core_r4.py); same columns as R3.build
        from rhythmcheck.pipeline import load_booster
        a, af = np.load({"align": "data/cache/core_aligned.npz"}.get(variant, f"data/cache/core_{variant}.npz")), load_booster("models/af_lgbm.txt")
        W, Fm, y, rec, rh = a["wave"], a["feat"], a["y"], a["rec"], a["rhythm"]
        X = np.zeros((len(y), NBASE), np.float32)
        for r in np.unique(rec):
            i = rec == r
            X[i] = segment_matrix(W[i], Fm[i], af)[:, :NBASE]
    A = np.zeros((len(y), NA + NR2 + NE), np.float32)
    for r in np.unique(rec):
        i = rec == r
        A[i] = extra_blocks(W[i], X[i])
    return W, np.column_stack([X[:, :NBASE], A]).astype(np.float32), y, rec, rh


def segment_matrix(W, feat, af_model):
    """Same column layout as build() for one uploaded segment (extract() features in beat order)."""
    pre = feat[:, 0]
    p_af = af_model.predict(F.af_inputs(pre)) if len(feat) else np.zeros(0)
    P = F.p_wave_features(W)
    C = F.context_features(pre, feat[:, 4], feat[:, F.FEATURE_NAMES.index("tmpl_corr")], P[:, 0])
    return np.column_stack([feat, p_af, P, C, extra_blocks(W, feat)]).astype(np.float32)


# ---------------- CORE ----------------
def core_eval(y, p, f, rec, st):
    out = R3.evaluate(y, p, f, rec, st)
    pc = crossfit(p, y, f, fit_vector)
    out["classwise_ece"] = classwise_ece(pc, y)[0]
    pred = p.argmax(1)
    low = [r for r in np.unique(rec) if ((rec == r) & (y == 2)).sum() >= 10 and (pred[(rec == r) & (y == 2)] == 2).mean() < 0.5]
    out["patients_V_lt_0.5"] = len(low)
    return out


def record(name, per_seed, extra):
    agg = {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))] for k in per_seed[0]}
    agg["per_seed_score"] = [s["score"] for s in per_seed]
    agg.update(extra)
    allres = json.loads(RES.read_text()) if RES.exists() else {}
    allres.setdefault(name, {}).update(agg)
    RES.write_text(json.dumps(allres, indent=1))
    keys = ["score", "ds1_S_se", "svdb_S_se", "highS_S_se", "ds1_S_ppv", "svdb_S_ppv", "ds1_V_se", "svdb_V_se",
            "ds1_V_ppv", "svdb_V_ppv", "F_se", "af_S_false_rate", "decision_ece", "decision_ece_ds1",
            "decision_ece_svdb", "classwise_ece", "review_cap90", "patients_V_lt_0.5"]
    print(name, {k: round(agg[k][0], 4) for k in keys if k in agg}, flush=True)


def cnn_oof(variant, W, X, y, rec):
    if variant == "ref":
        return R3.load_oof(CNN_OOF)
    f = OOF / f"CNN_{variant}.npy"
    if f.exists():
        return np.load(f)
    c, probs = M.FEATURE_SETS["rr_rhythm_af"], []
    for seed in range(3):
        fo, p = folds_for(seed, X, y, rec), np.zeros((len(y), M.K))
        for k in range(5):
            tr, te = np.where(fo != k)[0], np.where(fo == k)[0]
            p[te] = R3.fit_predict("cnn", c, seed, W, X, y, tr, te)
            print("cnn", variant, seed, k, flush=True)
        probs.append(p)
    P = np.stack(probs).astype(np.float32)
    np.save(f, P)
    return P


def cv(names):
    OOF.mkdir(parents=True, exist_ok=True)
    for variant in dict.fromkeys(CONFIGS[n][2] for n in names):
        W, X, y, rec, rh = build(variant)
        st, _ = strata(y, rec, rh)
        cnn = cnn_oof(variant, W, X, y, rec)
        for name in [n for n in names if CONFIGS[n][2] == variant]:
            _cv_one(name, W, X, y, rec, st, cnn)


def _cv_one(name, W, X, y, rec, st, cnn):
    c, t0, probs = cols(name), time.time(), []
    for seed in range(3):
        f, p = folds_for(seed, X, y, rec), np.zeros((len(y), M.K))
        for k in range(5):
            tr, te = np.where(f != k)[0], np.where(f == k)[0]
            p[te] = M.proba(M.fit_lgbm(X[tr][:, c], y[tr], 1.0, seed), X[te][:, c])
        probs.append(p)
    P = np.stack(probs).astype(np.float32)
    np.save(OOF / f"{name}.npy", P)
    E = (P + cnn) / 2
    np.save(OOF / f"E_{name}.npy", E)
    per_seed = [core_eval(y, E[s], folds_for(s, X, y, rec), rec, st) for s in range(3)]
    record(name, per_seed, {"cols": len(c), "seconds": round(time.time() - t0, 1)})


# ---------------- NH / LONG ----------------
def _ext_inputs(db, mode, pred, cnn):
    """Cached (segment matrix, CNN probabilities) for one stratum and mode ('ref' or 'det')."""
    fx, fc = OOF / f"ext_{db}_{mode}_X.npy", OOF / f"ext_{db}_{mode}_cnn.npy"
    if fx.exists() and fc.exists():
        return np.load(fx), np.load(fc)
    d = load_ext(db)
    Wk, Fk = ("ref_wave", "ref_feat") if mode == "ref" else ("det_wave", "det_feat")
    uk, sk = ("unit", "strip") if mode == "ref" else ("det_unit", "det_strip")
    ids = d[uk].astype(np.int64) * 10**9 + d[sk]
    X = np.zeros((len(ids), NBASE + NA + NR2 + NE), np.float32)
    pc = np.zeros((len(ids), M.K), np.float32)
    ccols = M.FEATURE_SETS[pred.cnn_side]
    for u in np.unique(ids):
        i = np.flatnonzero(ids == u)
        w = d[Wk][i].astype(np.float32)
        X[i] = segment_matrix(w, d[Fk][i], pred.af)
        pc[i] = cnn.predict_proba(w, X[i][:, ccols])
    np.save(fx, X); np.save(fc, pc)
    return X, pc


def _nsv(y, pr, valid, extra_pred=None):
    o = {}
    for c, n in ((1, "S"), (2, "V")):
        tp = int(((y == c) & (pr == c) & valid).sum())
        called = int(((pr == c) & valid).sum()) + (int((extra_pred == c).sum()) if extra_pred is not None else 0)
        o[f"{n}_se"], o[f"{n}_ppv"] = tp / max(1, int(((y == c) & valid).sum())), tp / max(1, called)
    return o


def ext_metrics(db, pr_ref, p_ref, pr_det, d):
    db = db.split("_")[0]
    y = d["sym"].astype(int)
    valid = (y != 1) & (d["qual"] <= 1) if db == "nh" else np.ones(len(y), bool)
    ri, di = d["match_ref"], d["match_det"]
    if len(pr_det) == 0:  # reference-mode only (AF2 NH OOF): e2e not computed
        pr_det = np.zeros(len(d["det_s"]), int)
    e2e = np.full(len(y), -1); e2e[ri] = pr_det[di]
    extra = np.ones(len(pr_det), bool); extra[di] = False
    if db == "nh":
        sq = dict(zip(d["strip"], d["qual"]))
        extra &= np.array([sq.get(s, 9) <= 1 for s in d["det_strip"]])
    o = {"ref": _nsv(y, pr_ref, valid), "e2e": _nsv(y, e2e, valid, pr_det[extra])}
    nv = valid & np.isin(y, [0, 2])
    o["decision_ece"] = decision_ece(p_ref[nv], pr_ref[nv], y[nv])
    o["false_S_rate_N"] = float((pr_ref[valid & (y == 0)] == 1).mean())
    afm = valid & d["af"] & (y == 0)
    o["af_false_S"] = float((pr_ref[afm] == 1).mean()) if afm.any() else None
    o["af_N_beats"] = int(afm.sum())
    pu = []
    for u in np.unique(d["unit"]):
        i = valid & (d["unit"] == u) & (y == 2)
        if i.sum() >= 10:
            pu.append(float((pr_ref[i] == 2).mean()))
    o["units_V_lt_0.5"] = int(sum(v < 0.5 for v in pu))
    return o


def full_cnn(variant, W, X, y, pred):
    """CNN partner fitted on all CORE patients (deploy-like): deployed C2 for 'ref', else retrained."""
    if variant == "ref":
        return pred.cnn
    f = OOF / f"cnn_full_{variant}.npz"
    if not f.exists():
        rng = np.random.default_rng(0)
        tr = np.flatnonzero((y != 0) | (rng.random(len(y)) < 0.3))  # as fit_predict("cnn")
        m = M.fit_cnn(W[tr], X[tr][:, M.FEATURE_SETS["rr_rhythm_af"]], y[tr], 1.0, 0)
        np.savez(f, **M.export_cnn(m))
    return M.NumpyCNN(dict(np.load(f)))


def ext(names):
    pred = Predictor.load("models")  # AF model (unchanged since round 2) and deployed C2 CNN
    built = {}
    for name in names:
        variant = CONFIGS[name][2]
        if variant not in built:
            built = {variant: build(variant)}
        W, X, y, rec, rh = built[variant]
        cnn = full_cnn(variant, W, X, y, pred)
        sfx = "" if variant == "ref" else "_" + variant
        c = cols(name)
        E = np.load(OOF / f"E_{name}.npy")
        vec = fit_vector(E.mean(0), y)  # display calibrator as deployed: on CORE OOF ensemble
        res = {}
        boosters = [M.fit_lgbm(X[:, c], y, 1.0, seed) for seed in range(3)]
        for db in ("nh", "long"):
            d = load_ext(db + sfx)
            per_seed = []
            Xr, cr = _ext_inputs(db + sfx, "ref", pred, cnn)
            Xd, cd = _ext_inputs(db + sfx, "det", pred, cnn)
            for b in boosters:
                pr_raw = (M.proba(b, Xr[:, c]) + cr) / 2
                pd_raw = (M.proba(b, Xd[:, c]) + cd) / 2
                per_seed.append(ext_metrics(db, pr_raw.argmax(1), vec(pr_raw), pd_raw.argmax(1), d))
            res[db] = per_seed
        rows = {}
        for db, ps in res.items():
            flat = {}
            for mode in ("ref", "e2e"):
                for k in ps[0][mode]:
                    flat[f"{db}_{mode}_{k}"] = [float(np.mean([s[mode][k] for s in ps])), float(np.std([s[mode][k] for s in ps]))]
            for k in ("decision_ece", "false_S_rate_N", "af_false_S", "units_V_lt_0.5", "af_N_beats"):
                if ps[0][k] is not None:
                    flat[f"{db}_{k}"] = [float(np.mean([s[k] for s in ps])), float(np.std([s[k] for s in ps]))]
            rows.update(flat)
        allres = json.loads(RES.read_text()) if RES.exists() else {}
        allres.setdefault(name, {}).update(rows)
        RES.write_text(json.dumps(allres, indent=1))
        print(name, {k: round(v[0], 4) for k, v in rows.items()}, flush=True)


def _nh_train_set():
    d = load_ext("nh")
    X, _ = _ext_inputs("nh", "ref", None, None)
    y = d["sym"].astype(int)
    keep = (d["qual"] <= 1) & np.isin(y, [0, 2])
    return X, y, keep, d


def cv_nh(names):
    """AF2: CORE folds as usual, NH subjects in 5 groups; fold k trains on CORE folds != k and NH groups
    != k. CORE OOF -> selection metrics; NH OOF (with the deployed C2 CNN, never trained on NH) -> NH
    metrics. LONG: fit on all CORE + all NH (seeds 0-2) + deployed C2 CNN."""
    from sklearn.model_selection import GroupKFold
    pred = Predictor.load("models")
    W, X, y, rec, rh = build("ref")
    st, _ = strata(y, rec, rh)
    cnn = R3.load_oof(CNN_OOF)
    Xn, yn, keep, dn = _nh_train_set()
    _, cnr = _ext_inputs("nh", "ref", pred, pred.cnn)
    for name in names:
        c = cols(NH_TRAIN[name])
        probs, nh_rows = [], []
        for seed in range(3):
            f = folds_for(seed, X, y, rec)
            fn = np.zeros(len(yn), int)
            for k, (_, te) in enumerate(GroupKFold(5, shuffle=True, random_state=seed).split(Xn, yn, dn["unit"])):
                fn[te] = k
            p, pn = np.zeros((len(y), M.K)), np.zeros((len(yn), M.K))
            for k in range(5):
                tr, te = np.where(f != k)[0], np.where(f == k)[0]
                trn = np.where((fn != k) & keep)[0]
                b = M.fit_lgbm(np.vstack([X[tr][:, c], Xn[trn][:, c]]), np.concatenate([y[tr], yn[trn]]), 1.0, seed)
                p[te] = M.proba(b, X[te][:, c])
                ten = np.where(fn == k)[0]
                pn[ten] = M.proba(b, Xn[ten][:, c])
            probs.append(p)
            E = (pn + cnr) / 2
            vec = fit_vector(((p + cnn[seed]) / 2), y)
            nh_rows.append(ext_metrics("nh", E.argmax(1), vec(E), np.zeros(0, int), dn))
            print(name, "seed", seed, "NH AF false-S", round(nh_rows[-1]["af_false_S"], 4), flush=True)
        P = np.stack(probs).astype(np.float32)
        np.save(OOF / f"{name}.npy", P)
        Ec = (P + cnn) / 2
        np.save(OOF / f"E_{name}.npy", Ec)
        per_seed = [core_eval(y, Ec[s], folds_for(s, X, y, rec), rec, st) for s in range(3)]
        extra = {f"nh_{k}": [float(np.mean([r[k] for r in nh_rows])), float(np.std([r[k] for r in nh_rows]))]
                 for k in ("decision_ece", "false_S_rate_N", "af_false_S", "units_V_lt_0.5")}
        extra.update({f"nh_ref_{k}": [float(np.mean([r["ref"][k] for r in nh_rows])), 0.0] for k in ("V_se", "V_ppv")})
        record(name, per_seed, extra)
        print(name, {k: round(v[0], 4) for k, v in extra.items()}, flush=True)


def f208(names):
    """Constraint C3 (within-208 temporal F check, as round 3): train on all other CORE patients + the
    first half of record 208, test on the second half. CNN half cached per alignment variant."""
    for variant in dict.fromkeys(CONFIGS[n][2] for n in names):
        W, X, y, rec, _ = build(variant)
        i208 = np.where(rec == 208)[0]
        half = i208[len(i208) // 2]
        tr = np.where((rec != 208) | (np.arange(len(y)) < half))[0]
        te = np.where((rec == 208) & (np.arange(len(y)) >= half))[0]
        fc = OOF / f"f208_cnn_{variant}.npy"
        if not fc.exists():
            np.save(fc, np.stack([R3.fit_predict("cnn", M.FEATURE_SETS["rr_rhythm_af"], s, W, X, y, tr, te) for s in range(3)]))
        cn = np.load(fc)
        for name in [n for n in names if CONFIGS[n][2] == variant]:
            c, rows = cols(name), []
            for s in range(3):
                p = (M.proba(M.fit_lgbm(X[tr][:, c], y[tr], 1.0, s), X[te][:, c]) + cn[s]) / 2
                r = metrics.per_class(y[te], p.argmax(1))
                rows.append(r["F"]["se"])
            allres = json.loads(RES.read_text()) if RES.exists() else {}
            allres.setdefault(name, {})["F_se_within208"] = [float(np.mean(rows)), float(np.std(rows))]
            RES.write_text(json.dumps(allres, indent=1))
            print(name, "within-208 F recall per seed", np.round(rows, 4).tolist(), flush=True)


if __name__ == "__main__":
    {"cv": cv, "ext": ext, "f208": f208, "cv_nh": cv_nh}[sys.argv[1]](sys.argv[2:])
