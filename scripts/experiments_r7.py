"""Round-7 experiments and frozen rule (research/EXPERIMENT_PLAN_R7.md). Development data only.

  validator : event validator, out-of-fold on CORE at five noise levels; thresholds; full-CORE fits (seeds 0-2)
  A7        : A7_flag on NH and LONG          D7 : D7_gate on NH and LONG (features re-extracted)
  B7 NAME   : S2 (baseline), B7_side or B7_past: CORE out-of-fold, NH, LONG, AFDB boundaries
  rule      : component rules and final pick -> results/r7/selection_r7.json
Usage: python -m scripts.experiments_r7 validator|A7|D7|B7 [NAME]|rule
"""
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, evalr7 as E, events, features as F, metrics, model as M
from rhythmcheck.pipeline import Predictor
from scripts import experiments_r3 as R3, experiments_r4 as R4, experiments_r6 as R6
from scripts.audit_r7 import C7, RES, hours_by_unit
from scripts.devext_r4 import load as load_ext
from scripts.experiments_r2 import strata
from scripts.r3_common import folds_for

SNR = (99.0, 12.0, 6.0, 0.0, -6.0)
QA, QD = 0.01, 0.0025  # frozen quantiles for theta_A and theta_D
TMPL = [F.FEATURE_NAMES.index(k) for k in ("tmpl_corr", "tmpl_qrs_corr", "ptp_ratio", "width_ratio")]
NEAR = 10


def save(name, obj):
    RES.mkdir(parents=True, exist_ok=True)
    rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (RES / f"{name}.json").write_text(json.dumps({"code_revision": rev, **obj}, indent=1, default=float))


# ---------------- event validator ----------------
def fit_validator(X, y, seed):
    """y: matched reference class, -1 = extra. Extras weigh 1 in total; matched N, S and V 1/3 each (F, Q with V)."""
    import lightgbm as lgb
    w = np.zeros(len(y))
    for m, t in ((y < 0, 1.0), (y == 0, 1 / 3), (y == 1, 1 / 3), (y >= 2, 1 / 3)):
        w[m] = t / max(1, m.sum())
    return lgb.LGBMClassifier(n_estimators=200, num_leaves=15, learning_rate=0.05, min_child_samples=200, subsample=0.8,
                              subsample_freq=1, colsample_bytree=0.8, random_state=seed, verbose=-1, n_jobs=6).fit(X, y >= 0, sample_weight=w * len(y) / w.sum())


def validator():
    d = np.load(C7 / "ev_core.npz")
    X, y, rec, snr = np.column_stack([d["ev"], d["tm"]]).astype(np.float32), d["y"], d["rec"], d["snr"]
    _, Xc, yc, rc, _ = R4.build("ref")
    oof, out = np.zeros((3, len(y)), np.float32), {"features": events.EVENT_NAMES + [F.FEATURE_NAMES[i] for i in TMPL], "seeds": {}}
    for s in range(3):
        f = folds_for(s, Xc, yc, rc)
        fold_of = {int(r): int(f[rc == r][0]) for r in np.unique(rc)}
        fe = np.vectorize(fold_of.get)(rec)
        for k in range(5):
            oof[s, fe == k] = fit_validator(X[fe != k], y[fe != k], s).predict_proba(X[fe == k])[:, 1]
        tA = float(np.quantile(oof[s, y == 2], QA))
        tD = float(min(np.quantile(oof[s, y == c], QD) for c in (0, 1, 2)))
        r = {"theta_A": tA, "theta_D": tD, "folds": {str(k): sorted(int(a) for a in fold_of if fold_of[a] == k) for k in range(5)}}
        for q in SNR:
            m = snr == q
            r[f"snr_{q:g}"] = {t: {"V_kept": E.rate((m & (y == 2) & (oof[s] >= th)).sum(), (m & (y == 2)).sum()),
                                   "N_kept": E.rate((m & (y == 0) & (oof[s] >= th)).sum(), (m & (y == 0)).sum()),
                                   "S_kept": E.rate((m & (y == 1) & (oof[s] >= th)).sum(), (m & (y == 1)).sum()),
                                   "extra_removed": E.rate((m & (y < 0) & (oof[s] < th)).sum(), (m & (y < 0)).sum())}
                               for t, th in (("A", tA), ("D", tD))}
        out["seeds"][s] = r
        fit_validator(X, y, s).booster_.save_model(C7 / f"validator_{s}.txt")
        print(s, json.dumps({k: v for k, v in r.items() if k != "folds"}), flush=True)
    out["theta_A"] = float(np.mean([out["seeds"][s]["theta_A"] for s in range(3)]))
    out["theta_D"] = float(np.mean([out["seeds"][s]["theta_D"] for s in range(3)]))
    save("validator", out)


def validity(db, d):
    """[3 seeds, detections] P(event is a heartbeat) from the full-CORE validators."""
    import lightgbm as lgb
    X = np.column_stack([np.load(C7 / f"ev_{db}.npz")["ev"], d["det_feat"][:, TMPL]])
    return np.stack([lgb.Booster(model_file=str(C7 / f"validator_{s}.txt")).predict(X) for s in range(3)])


# ---------------- end-to-end evaluation of a set of final events ----------------
def table(db, d, lab, ref, unit, strip, pr, flag, conf, judged=None):
    """Per-patient rows for one pipeline output. lab: matched reference class or -1; ref: matched reference index."""
    excl, hrs = ((1,), hours_by_unit(db, d)) if db == "nh" else ((), hours_by_unit(db, d))
    sq = dict(zip(d["strip"], d["qual"]))
    qd = np.array([sq.get(s, 9) for s in strip]) if db == "nh" else np.zeros(len(strip), int)
    y, af = d["sym"].astype(int), d["af"]
    judged = np.ones(len(pr), bool) if judged is None else judged
    rows = {}
    strata_ = ((0, "NH_clean"), (1, "NH_N1"), (2, "NH_N2")) if db == "nh" else ((0, "LONG"),)
    for q, nm in strata_:
        for u in (sorted({k[0] for k in hrs if k[1] == q}) if db == "nh" else sorted(hrs)):
            m = (unit == u) & (qd == q)
            rm = (d["unit"] == u) & ((d["qual"] == q) if db == "nh" else True)
            mm = m & (lab >= 0)
            h = hrs[(u, q)] if db == "nh" else hrs[u]
            r = E.v_summary(lab[m], pr[m] == 2, (rm & (y == 2)).sum(), h, excl)
            r["V_flagged"] = int((m & (lab == 2) & flag).sum())
            for c, n in ((0, "N"), (2, "V")):
                r[f"{n}_ref"], r[f"{n}_det"] = int((rm & (y == c)).sum()), int((m & (lab == c)).sum())
            r["events"], r["flagged"] = int(m.sum()), int((m & flag).sum())
            r["Q_calls"] = int((m & (pr == 4)).sum())
            a = mm & af[np.maximum(ref, 0)] & (lab == 0) & (qd <= 1)
            r["af_N"], r["af_falseS"] = int(a.sum()), int((a & (pr == 1)).sum())
            if db == "long":
                r["S_ref"], r["S_true"] = int((rm & (y == 1)).sum()), int((m & (lab == 1) & (pr == 1)).sum())
            rows[f"{nm}|{u}"] = r
    valid = (lab >= 0) & ~np.isin(lab, list(excl)) & judged & (qd <= 1)
    ece = R4.decision_ece if hasattr(R4, "decision_ece") else R6.decision_ece
    P = np.zeros((int(valid.sum()), M.K)); P[np.arange(len(P)), pr[valid]] = conf[valid]
    return rows, float(ece(P, pr[valid], lab[valid]))


def pooled(rows, prefix, num, den, other=None, alpha=0.05):
    ks = [k for k in rows if k.startswith(prefix)]
    g = {}
    for k in ks:  # one patient = one resampling unit, also when it has strips in several strata
        g.setdefault(k.split("|")[1], []).append(k)
    f = lambda R, fn: [sum(fn(R[k]) for k in v) for v in g.values()]
    o = None if other is None else (f(other, num), f(other, den))
    return E.cluster_bootstrap(f(rows, num), f(rows, den), o, alpha=alpha)


FALSE = lambda r: sum(r[b] for b in E.BUCKETS if b.startswith("false"))
G = lambda k: (lambda r: r[k])


def summarise(rows, ece, db):
    out = {"decision_ece": ece}
    for nm in (("NH_clean", "NH_N1", "NH_N2", "NH_") if db == "nh" else ("LONG",)):
        o = {"V_recall": pooled(rows, nm, G("true_V"), G("ref_V")), "false_V_per_h": pooled(rows, nm, FALSE, G("hours")),
             "V_precision": pooled(rows, nm, G("true_V"), lambda r: r["true_V"] + FALSE(r)),
             "V_capture": pooled(rows, nm, G("V_flagged"), G("ref_V")), "flagged_share": pooled(rows, nm, G("flagged"), G("events")),
             "Se_N": pooled(rows, nm, G("N_det"), G("N_ref")), "Se_V": pooled(rows, nm, G("V_det"), G("V_ref")),
             "af_false_S": pooled(rows, nm, G("af_falseS"), G("af_N")), "counts": {b: sum(r[b] for k, r in rows.items() if k.startswith(nm)) for b in (*E.BUCKETS, "ref_V", "hours", "Q_calls", "events")}}
        if db == "long":
            o["S_recall"] = pooled(rows, nm, G("S_true"), G("S_ref"))
        out["NH_pooled" if nm == "NH_" else nm] = o
    return out


def shown(pred, P):
    """(decision, shown confidence) from raw ensemble probabilities, exactly as Predictor.predict."""
    a, b = (np.asarray(v) for v in pred.meta["vector"])
    z = np.log(np.clip(P, 1e-12, 1)) * a + b
    z = np.exp(z - z.max(1, keepdims=True)); z /= z.sum(1, keepdims=True)
    pr = P.argmax(1)
    return pr, z[np.arange(len(pr)), pr]


def raw_proba(pred, w, f):
    """Ensemble mean before temperature: what shown() and the s2 cache expect. predict_proba alone applies T."""
    return M.apply_temperature(pred.predict_proba(w, f), 1.0 / pred.T)


def s2_events(db, d, pred):
    P = np.load(C7 / f"s2_{db}.npz")["p_det"]
    pr, conf = shown(pred, P)
    ref = np.full(len(pr), -1); ref[d["match_det"]] = d["match_ref"]
    lab = np.where(ref >= 0, d["sym"].astype(int)[np.maximum(ref, 0)], -1)
    return lab, ref, d["det_unit"], d["det_strip"], pr, (pr != 0) | (conf < pred.tau), conf


def a7():
    pred, th = Predictor.load("models"), json.loads((RES / "validator.json").read_text())["theta_A"]
    out = {"theta_A": th}
    for db in ("nh", "long"):
        d = load_ext(db)
        lab, ref, un, st, pr, fl, conf = s2_events(db, d, pred)
        base, be = table(db, d, lab, ref, un, st, pr, fl, conf)
        v = validity(db, d)
        out[f"S2_{db}"] = {"summary": summarise(base, be, db), "rows": base}
        for s in range(3):
            unc = (pr == 2) & (v[s] < th)
            rows, ece = table(db, d, lab, ref, un, st, np.where(unc, 4, pr), fl | unc, conf, ~unc)
            out[f"A7_{db}_{s}"] = {"summary": summarise(rows, ece, db), "rows": rows, "diff": diffs(rows, base, db), "uncertain": int(unc.sum())}
        show(db, out, "A7")
    save("A7_flag", out)


def diffs(rows, base, db):
    """Paired patient-bootstrap differences candidate - S2."""
    o = {}
    for nm in (("NH_clean", "NH_N1", "NH_N2", "NH_") if db == "nh" else ("LONG",)):
        k = "NH_pooled" if nm == "NH_" else nm
        o[k] = {"false_V_per_h_975": pooled(rows, nm, FALSE, G("hours"), base, 0.025), "V_recall": pooled(rows, nm, G("true_V"), G("ref_V"), base),
                "af_false_S": pooled(rows, nm, G("af_falseS"), G("af_N"), base)}
    return o


def show(db, out, tag):
    b = out[f"S2_{db}"]["summary"]
    for nm in (k for k in b if k != "decision_ece"):
        c = [out[f"{tag}_{db}_{s}"]["summary"][nm] for s in range(3)]
        g = lambda o, k: o[k]["est"] if not isinstance(o[k]["est"], str) else float("nan")
        print(nm, {k: (round(g(b[nm], k), 4), round(float(np.mean([g(x, k) for x in c])), 4)) for k in b[nm] if k != "counts"}, flush=True)


# ---------------- D7: remove events before feature extraction ----------------
def _regate(job):
    db, u, keep3 = job
    import wfdb
    pred = Predictor.load("models")
    c = dict(np.load(f"data/cache/devext/{db}/{u}.npz"))
    s2 = []
    for strip in np.unique(c["det_strip"]) if len(c["det_strip"]) else []:
        i, j = np.flatnonzero(c["det_strip"] == strip), np.flatnonzero(c["strip"] == strip)
        sig = None
        for s in range(3):
            k = i[keep3[s][i]]
            if len(k) == len(i):
                s2.append((s, i, None, None, None))  # unchanged strip: the cached S2 output applies
                continue
            if sig is None:
                if db == "nh":
                    t = f"{int(strip):d}"
                    p = next(Path("data/nhdb/wfdb_files").glob(f"{u}-{t[len(str(int(u))):]}.hea"))
                    r = wfdb.rdrecord(str(p.with_suffix("")))
                    sig = dsp.preprocess(r.p_signal[:, 0].astype(np.float32), r.fs)
                else:
                    raw, fs, *_ = data.load_annotated(Path("data/ltdb") / u)
                    sig = dsp.preprocess(raw, fs)
            if len(k) == 0:
                s2.append((s, k, np.zeros((0, M.K), np.float32), np.zeros(0, int), j))
                continue
            w, f = F.extract(sig, c["det_s"][k])
            P = raw_proba(pred, w, f).astype(np.float32)
            ri, di = metrics.match_peaks(c["ref_s"][j], c["det_s"][k], int(0.15 * data.FS))
            ref = np.full(len(k), -1); ref[di] = j[ri]
            s2.append((s, k, P, ref, j))
    return u, s2


def d7():
    pred, th = Predictor.load("models"), json.loads((RES / "validator.json").read_text())["theta_D"]
    out = {"theta_D": th}
    for db in ("nh", "long"):
        d, t0 = load_ext(db), time.time()
        lab, ref, un, st, pr, fl, conf = s2_events(db, d, pred)
        base, be = table(db, d, lab, ref, un, st, pr, fl, conf)
        out[f"S2_{db}"] = {"summary": summarise(base, be, db), "rows": base}
        keep = validity(db, d) >= th
        P0 = np.load(C7 / f"s2_{db}.npz")["p_det"]
        units = [p.stem for p in sorted(Path(f"data/cache/devext/{db}").glob("*.npz"))]
        o0 = {u: np.flatnonzero(un == int(u)) for u in units}
        r0 = {u: int(np.flatnonzero(d["unit"] == int(u))[0]) if (d["unit"] == int(u)).any() else 0 for u in units}
        Ps, refs = np.repeat(P0[None], 3, 0), np.repeat(ref[None], 3, 0)
        with ProcessPoolExecutor(3) as ex:
            for u, res in ex.map(_regate, [(db, u, keep[:, o0[u]]) for u in units]):
                for s, k, P, rf, j in res:
                    if P is None:
                        continue
                    g = o0[u][k]
                    Ps[s, g], refs[s, g] = P, np.where(rf >= 0, rf + r0[u], -1)
        for s in range(3):
            k = keep[s]
            prc, cf = shown(pred, Ps[s][k])
            rf = refs[s][k]
            lb = np.where(rf >= 0, d["sym"].astype(int)[np.maximum(rf, 0)], -1)
            rows, ece = table(db, d, lb, rf, un[k], st[k], prc, (prc != 0) | (cf < pred.tau), cf)
            out[f"D7_{db}_{s}"] = {"summary": summarise(rows, ece, db), "rows": rows, "diff": diffs(rows, base, db), "removed": int((~k).sum())}
        print(db, round(time.time() - t0), "s"); show(db, out, "D7")
    save("D7_gate", out)


# ---------------- B7: one-sided AF context ----------------
def side(p, groups, which, n=20):
    """Mean p_af of the next / previous n beats (self excluded; own value where that side is empty)."""
    out = np.zeros((len(p), 2), np.float32)
    b = np.flatnonzero(np.diff(groups, prepend=groups[0] - 1)) if len(p) else []
    for i0, i1 in zip(b, [*b[1:], len(p)]):
        out[i0:i1] = F.side_features(p[i0:i1], n)
    return out[:, [0, 1] if which == "side" else [1]]


def _core_seed(job):
    y, p, f, rec, st = job
    row = R4.core_eval(y, p, f, rec, st)
    row.update(R6.calib_extras(R6.crossfit(p, y, f, R6.fit_vector), y))
    return row


def b7(name):
    if name != "S2" and (RES / f"{name}.json").exists():  # deterministic; delete the file to recompute
        return print(name, "already computed")
    t0, pred = time.time(), Predictor.load("models")
    which = {"S2": None, "B7_side": "side", "B7_past": "past"}[name]
    spec, iaf = R6.SPECS["S2"], len(F.FEATURE_NAMES)
    ad = lambda X, g: X if which is None else np.column_stack([X, side(X[:, iaf], g, which)])
    W, X, Xa, _, y, rec, rh = R6.core(spec)
    assert (np.diff(np.flatnonzero(np.diff(rec, prepend=-1))) > 0).all() and len(np.unique(rec)) == (np.diff(rec, prepend=-1) != 0).sum(), "records must be contiguous"
    Xa = ad(Xa, rec)
    nb = Xa.shape[1] - X.shape[1]
    c = R6.lcols(X.shape[1], nb)
    st, _ = strata(y, rec, rh)
    cnn, probs = R3.load_oof(R4.CNN_OOF), []
    del W
    for s in range(3):
        f, p = folds_for(s, X, y, rec), np.zeros((len(y), M.K))
        for k in range(5):
            p[f == k] = M.proba(M.fit_lgbm(Xa[f != k][:, c], y[f != k], 1.0, s), Xa[f == k][:, c])
        probs.append(p); print(name, "seed", s, round(time.time() - t0), "s", flush=True)
    Ec = (np.stack(probs).astype(np.float32) + cnn) / 2
    np.save(C7 / f"E_{name}.npy", Ec)
    with ProcessPoolExecutor(3) as ex:
        per_seed = list(ex.map(_core_seed, [(y, Ec[s], folds_for(s, X, y, rec), rec, st) for s in range(3)]))
    print(name, "core metrics", round(time.time() - t0), "s", flush=True)
    num = lambda k: [float(np.mean([r[k] for r in per_seed])), float(np.std([r[k] for r in per_seed]))]
    out = {"core": {k: num(k) for k in per_seed[0] if isinstance(per_seed[0][k], (int, float))},
           "patient_recall": R6.patient_recall(Ec.mean(0).argmax(1), y, rec)}
    i208 = np.where(rec == 208)[0]; half = i208[len(i208) // 2]
    tr = (rec != 208) | (np.arange(len(y)) < half); te = ~tr
    cn = np.load(R4.OOF / "f208_cnn_ref.npy")
    fs = [((((M.proba(M.fit_lgbm(Xa[tr][:, c], y[tr], 1.0, s), Xa[te][:, c]) + cn[s]) / 2).argmax(1) == 3) & (y[te] == 3)).sum() / (y[te] == 3).sum() for s in range(3)]
    out["F_within208"] = float(np.mean(fs))
    # S recall outside AF per patient (seed-mean counts)
    naf = ~np.isin(rh, ["AFIB", "AFL"]); pat = np.unique(rec)
    hit = np.mean([(Ec[s].argmax(1) == 1) for s in range(3)], 0)
    out["S_nonAF"] = {str(int(r)): [float(hit[(rec == r) & (y == 1) & naf].sum()), int(((rec == r) & (y == 1) & naf).sum())] for r in pat}
    out["AF_N_core"] = {str(int(r)): [float(hit[(rec == r) & (y == 0) & ~naf].sum()), int(((rec == r) & (y == 0) & ~naf).sum())] for r in pat if ((rec == r) & ~naf).any()}
    vec = R6.fit_vector(Ec.mean(0), y)
    boosters = [M.fit_lgbm(Xa[:, c], y, 1.0, s) for s in range(3)]
    for db in ("nh", "long"):
        d = load_ext(db)
        ref = np.full(len(d["det_s"]), -1); ref[d["match_det"]] = d["match_ref"]
        lab = np.where(ref >= 0, d["sym"].astype(int)[np.maximum(ref, 0)], -1)
        Xd, cd = R4._ext_inputs(db, "det", pred, pred.cnn)
        gd = d["det_unit"].astype(np.int64) * 10**9 + d["det_strip"]
        Xd = ad(np.column_stack([Xd, R6.blocks(spec, d["det_wave"], d["det_feat"], gd)]), gd)
        ce = R6.lcols(R4._ext_inputs(db, "det", pred, pred.cnn)[0].shape[1], nb)
        for s, b in enumerate(boosters):
            P = (M.proba(b, Xd[:, ce]) + cd) / 2
            pr = P.argmax(1); cf = vec(P)[np.arange(len(pr)), pr]
            rows, ece = table(db, d, lab, ref, d["det_unit"], d["det_strip"], pr, (pr != 0) | (cf < pred.tau), cf)
            out[f"{db}_{s}"] = {"summary": summarise(rows, ece, db), "rows": rows}
        print(name, db, round(time.time() - t0), "s", flush=True)
    afr = {}
    cols = pred.lgbm_cols()
    for p in sorted((C7 / "afdb").glob("*.npz")):
        d = np.load(p); ok = d["rhythm"] >= 0
        Xf = d["X"][:, cols]
        if which:
            Xf = np.column_stack([Xf, side(d["X"][:, iaf], np.zeros(len(Xf), int), which)])
        hit = np.mean([((M.proba(b, Xf) + d["cnn"]) / 2).argmax(1) == 1 for b in boosters], 0)[ok]
        af = d["rhythm"][ok]
        since, to, ln = E.af_distance(af)
        r = {}
        for nm, m in (("AF_onset", (af == 1) & (since < NEAR)), ("AF_offset", (af == 1) & (to < NEAR)), ("AF_near", (af == 1) & (np.minimum(since, to) < NEAR)),
                      ("AF_stable", (af == 1) & (np.minimum(since, to) >= 80)), ("AF_all", af == 1), ("AF_ep<30", (af == 1) & (ln < 30)),
                      ("AF_ep30-100", (af == 1) & (ln >= 30) & (ln < 100)), ("nonAF_near", (af == 0) & (np.minimum(since, to) < NEAR)), ("nonAF_stable", (af == 0) & (np.minimum(since, to) >= 80))):
            r[nm] = [float(hit[m].sum()), int(m.sum())]
        afr[p.stem] = r
    out["afdb"] = afr
    out["seconds"] = round(time.time() - t0)
    save(f"B7_{name}" if name == "S2" else name, out)
    print(name, {k: round(out["core"][k][0], 4) for k in ("score", "ds1_S_se", "svdb_S_se", "ds1_S_ppv", "svdb_S_ppv", "ds1_V_se", "svdb_V_se", "highS_S_se", "af_S_false_rate", "decision_ece")},
          {k: round(sum(v[k][0] for v in afr.values()) / max(1, sum(v[k][1] for v in afr.values())), 4) for k in r}, out["seconds"], "s")


if __name__ == "__main__":
    a = sys.argv[1:]
    {"validator": validator, "A7": a7, "D7": d7, "B7": lambda: b7(a[1]), "rule": lambda: __import__("scripts.rule_r7", fromlist=["main"]).main()}[a[0]]()
