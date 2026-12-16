"""Round-3 development experiments (project_memory/ROUND3_PROTOCOL.md). Dev pool only (DS1 + svdb).

Same patient folds as round 2 (GroupKFold(5, shuffle, seeds 0-2)). Each config = round-2 model kind
+ feature set + extra round-3 feature blocks. Class decisions = argmax of the model; displayed
probabilities = cross-fitted vector scaling (accepted D5); both reported.

Usage:
  python -m scripts.experiments_r3 run CONFIG [...]
  python -m scripts.experiments_r3 ens NAME_A NAME_B        # probability mean of two OOF arrays
  python -m scripts.experiments_r3 cmp CANDIDATE PARENT     # paired per-seed comparison
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from rhythmcheck import features as F, metrics, model as M
from scripts.calib_r3 import decision_ece, review_at_capture
from scripts.experiments_r2 import load_pool, strata, summarize
from scripts.r3_common import RES, crossfit, fit_vector, folds_for

OOF = Path("results/oof_r3")
NX = len(M.X_NAMES)  # 73 round-2 columns (features + p_af)
NP = len(F.P_NAMES)
BLOCKS = {"P": list(range(NX, NX + NP)),
          "CTX": list(range(NX + NP, NX + NP + len(F.CTX_NAMES))),
          # ablation: context without any P-wave-derived column
          "CTXrr": [NX + NP + i for i, n in enumerate(F.CTX_NAMES) if not n.startswith(("pc_", "run_oddp"))]}
CONFIGS = {  # name: (kind, round-2 feature set, extra blocks)
    "A1_lgbm_all_P": ("lgbm", "all_rhythm_af", ["P"]),
    "A1_cnn_rhythmaf_P": ("cnn", "rr_rhythm_af", ["P"]),
    "A2_lgbm_all_P_ctx": ("lgbm", "all_rhythm_af", ["P", "CTX"]),
    "A2_lgbm_all_ctxrr": ("lgbm", "all_rhythm_af", ["CTXrr"]),
    "A3_seq_P": ("seq", "seq_base", ["P"]),
    "C1_hier_all": ("hier", "all_rhythm_af", []),
    "C1_hier_all_P": ("hier", "all_rhythm_af", ["P"]),
    # added after A2_lgbm_all_ctxrr was accepted (new parent); A1 rejected, so A3 runs without P
    "C1_hier_ctxrr": ("hier", "all_rhythm_af", ["CTXrr"]),
    "A3_seq": ("seq", "seq_base", []),
}


def build():
    W, X, y, rec, rh = load_pool()
    P = np.zeros((len(y), NP), np.float32)
    C = np.zeros((len(y), len(F.CTX_NAMES)), np.float32)
    tc = F.FEATURE_NAMES.index("tmpl_corr")
    for r in np.unique(rec):
        i = rec == r
        P[i] = F.p_wave_features(W[i])
        C[i] = F.context_features(X[i, 0], X[i, 4], X[i, tc], P[i, 0])
    return W, np.column_stack([X, P, C]).astype(np.float32), y, rec, rh


# A3 sequence inputs: RR, rhythm, record-relative and QRS/T scalar morphology, p_af (no raw waveform)
SEQ_BASE = [M.X_NAMES.index(n) for n in F.RR_NAMES + F.EXTRA_NAMES + F.RHYTHM_NAMES + F.REC_NAMES +
            ["qrs_ptp", "qrs_energy", "qrs_width", "t_max", "t_min", "p_energy", "p_af"]]


def cols(fs, blocks):
    base = SEQ_BASE if fs == "seq_base" else M.CNN_SIDE if fs == "cnn_side" else M.FEATURE_SETS[fs]
    return list(base) + [c for b in blocks for c in BLOCKS[b]]


def fit_predict(kind, c, seed, W, X, y, tr, te, n_sub=0.3):
    if kind in ("lgbm", "lgbm_reg"):
        return M.proba(M.fit_lgbm(X[tr][:, c], y[tr], 1.0, seed, strong_reg=kind == "lgbm_reg"), X[te][:, c])
    if kind == "hier":  # C1: stage 1 N vs abnormal, stage 2 S/V/F/Q among abnormal (balanced in each)
        def sub_proba(m, Xt):  # num_class=K but only len(classes_) labels seen: map encoded columns back
            q, out = m.predict_proba(Xt), np.zeros((len(Xt), M.K))
            out[:, m.classes_] = q[:, :len(m.classes_)]
            return out
        ab = (y[tr] != 0).astype(int)
        s1 = sub_proba(M.fit_lgbm(X[tr][:, c], ab, 1.0, seed), X[te][:, c])[:, :2]
        s1 = s1 / np.maximum(s1.sum(1, keepdims=True), 1e-12)
        a_tr = tr[y[tr] != 0]
        s2 = sub_proba(M.fit_lgbm(X[a_tr][:, c], y[a_tr], 1.0, seed), X[te][:, c])[:, 1:]
        s2 = s2 / np.maximum(s2.sum(1, keepdims=True), 1e-12)
        return np.column_stack([s1[:, 0], s1[:, 1:2] * s2])
    if kind == "seq":  # A3: folds are whole patients, so tr / te are whole records in beat order
        from rhythmcheck import seq
        m = seq.fit_seq(X[tr][:, c], y[tr], rec_g[tr], seed, weights=M.class_weights(y[tr]))
        out = np.zeros((len(te), M.K))
        for r in np.unique(rec_g[te]):
            j = rec_g[te] == r
            out[j] = m.predict_proba(X[te][j][:, c])
        return out
    if kind == "cnn":
        rng = np.random.default_rng(seed)
        tr = tr[(y[tr] != 0) | (rng.random(len(tr)) < n_sub)]  # as round 2
        return M.fit_cnn(W[tr], X[tr][:, c], y[tr], 1.0, seed).predict_proba(W[te], X[te][:, c])
    raise ValueError(kind)


def evaluate(y, p, f, rec, st):
    out = summarize(y, p, f, rec, st)  # round-2 comparable (decisions = argmax p)
    pred = p.argmax(1)
    r = metrics.per_class(y, pred)
    pc = crossfit(p, y, f, fit_vector)  # displayed probabilities (D5)
    tau, rev, cap = review_at_capture(pc[np.arange(len(y)), pred], pred, y)
    out.update({"F_se": r["F"]["se"], "F_ppv": r["F"]["ppv"], "S_to_V": int(((y == 1) & (pred == 2)).sum()),
                "V_to_S": int(((y == 2) & (pred == 1)).sum()), "decision_ece": decision_ece(pc, pred, y),
                "tau_cap90": tau, "review_cap90": rev})
    for s in ("ds1", "svdb"):
        out[f"decision_ece_{s}"] = decision_ece(pc[st[s]], pred[st[s]], y[st[s]])
    return out


def record(name, per_seed, extra):
    agg = {k: [float(np.mean([s[k] for s in per_seed])), float(np.std([s[k] for s in per_seed]))] for k in per_seed[0]}
    agg["per_seed_score"] = [s["score"] for s in per_seed]
    agg.update(extra)
    allres = json.loads(RES.read_text()) if RES.exists() else {}
    allres[name] = agg
    RES.write_text(json.dumps(allres, indent=1))
    keys = ["score", "ds1_S_se", "svdb_S_se", "highS_S_se", "ds1_S_ppv", "svdb_S_ppv", "ds1_V_se", "svdb_V_se",
            "F_se", "af_S_false_rate", "S_to_V", "decision_ece", "decision_ece_ds1", "decision_ece_svdb", "review_cap90"]
    print(name, {k: round(agg[k][0], 4) for k in keys}, flush=True)


rec_g = None  # record id per beat, set by run() (needed by the sequence model)


def run(names):
    global rec_g
    W, X, y, rec, rh = build()
    rec_g = rec
    st, _ = strata(y, rec, rh)
    OOF.mkdir(parents=True, exist_ok=True)
    for name in names:
        kind, fs, blocks = CONFIGS[name]
        c, t0, per_seed, probs = cols(fs, blocks), time.time(), [], []
        for seed in range(3):
            f, p = folds_for(seed, X, y, rec), np.zeros((len(y), M.K))
            for k in range(5):
                tr, te = np.where(f != k)[0], np.where(f == k)[0]
                p[te] = fit_predict(kind, c, seed, W, X, y, tr, te)
            per_seed.append(evaluate(y, p, f, rec, st)); probs.append(p)
        np.save(OOF / f"{name}.npy", np.stack(probs).astype(np.float32))
        record(name, per_seed, {"config": [kind, fs, blocks], "seconds": round(time.time() - t0, 1)})


def load_oof(name):
    for d in (OOF, Path("results/oof_r2")):
        if (d / f"{name}.npy").exists():
            return np.load(d / f"{name}.npy")
    raise FileNotFoundError(name)


def ens(names):
    W, X, y, rec, rh = load_pool()
    st, _ = strata(y, rec, rh)
    P = np.mean([load_oof(n) for n in names], 0)
    per_seed = [evaluate(y, P[s], folds_for(s, X, y, rec), rec, st) for s in range(3)]
    name = "E3_" + "+".join(names)
    np.save(OOF / f"{name}.npy", P.astype(np.float32))
    record(name, per_seed, {"config": ["ensemble", names]})


def cmp(a, b):
    r = json.loads(RES.read_text())
    da = np.array(r[a]["per_seed_score"]) - np.array(r[b]["per_seed_score"])
    print(f"{a} vs {b}: score delta per seed {np.round(da, 4).tolist()}, mean {da.mean():+.4f}; "
          f"highS S {r[a]['highS_S_se'][0] - r[b]['highS_S_se'][0]:+.4f}; AF false-S "
          f"{r[a]['af_S_false_rate'][0] - r[b]['af_S_false_rate'][0]:+.4f}; F {r[a]['F_se'][0] - r[b]['F_se'][0]:+.4f}; "
          f"S->V {r[a]['S_to_V'][0] - r[b]['S_to_V'][0]:+.0f}")


if __name__ == "__main__":
    {"run": run, "ens": ens, "cmp": lambda n: cmp(*n)}[sys.argv[1]](sys.argv[2:])
