"""Rhythm model: P(atrial fibrillation/flutter) per beat from RR intervals only.

Trained on the MIT-BIH Atrial Fibrillation DB (afdb: 25 long recordings, rhythm annotations,
unaudited QRS times; no signals needed), which shares no patients with MIT-BIH Arrhythmia, svdb
or INCART. Validated by record-grouped CV on afdb and on the DS1 rhythm annotations (DS2 and
INCART untouched). Output: models/af_lgbm.txt, results/af_model.json.
"""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import wfdb
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

from rhythmcheck import data, features as F
from rhythmcheck.pipeline import save_booster

AF = ("AFIB", "AFL")
af_inputs = F.af_inputs


def load_afdb(step=4):
    X, Y, G = [], [], []
    for hea in sorted(Path("data/afdb").glob("*.hea")):
        path = str(hea.with_suffix(""))
        try:
            q = wfdb.rdann(path, "qrs")
        except Exception:
            continue
        a = wfdb.rdann(path, "atr")
        fs = q.fs or 250
        changes = [(s, n.strip("\x00 ").lstrip("(")) for s, n in zip(a.sample, a.aux_note) if n]
        lab = np.zeros(len(q.sample), int)
        for (s0, rh), nxt in zip(changes, changes[1:] + [(np.inf, "")]):
            lab[(q.sample >= s0) & (q.sample < nxt[0])] = rh in AF
        pre = np.diff(q.sample, prepend=q.sample[0] - fs) / fs
        f = af_inputs(pre)
        X.append(f[::step]); Y.append(lab[::step]); G.append(np.full(len(f[::step]), int(hea.stem)))
    return np.concatenate(X), np.concatenate(Y), np.concatenate(G)


def fit(X, y):
    return lgb.LGBMClassifier(n_estimators=200, num_leaves=15, min_child_samples=200, learning_rate=0.05,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1).fit(X, y)


def main():
    X, y, g = load_afdb()
    oof = np.zeros(len(y))
    for tr, te in GroupKFold(5).split(X, y, g):
        oof[te] = fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    m = fit(X, y)
    # DS1 check: rhythm-annotated MIT-BIH training patients (feature = what the pipeline computes)
    b, rh = np.load("data/cache/beats.npz"), np.load("data/cache/pool_mitdb.npz")["rhythm"]
    ds1 = np.isin(b["rec"], data.DS1)
    p_ds1 = np.concatenate([m.predict_proba(af_inputs(b["feat"][b["rec"] == r, 0]))[:, 1] for r in data.DS1])
    y_ds1 = np.isin(rh[ds1], AF)
    out = {"afdb_records": int(len(np.unique(g))), "afdb_beats_used": int(len(y)), "afdb_af_frac": float(y.mean()),
           "afdb_cv_auc": float(roc_auc_score(y, oof)), "ds1_auc": float(roc_auc_score(y_ds1, p_ds1)),
           "ds1_mean_p_af_in_af": float(p_ds1[y_ds1].mean()), "ds1_mean_p_af_non_af": float(p_ds1[~y_ds1].mean()),
           "ds1_S_beats_p_af_gt_0.5": float((p_ds1[b["y"][ds1] == 1] > 0.5).mean())}
    # SVT check (dev pool, svdb): p_af inside the regular fast S run of svdb 865 should stay low
    sv = np.load("data/cache/pool_svdb.npz")
    i = sv["rec"] == 865
    p865 = m.predict_proba(af_inputs(sv["feat"][i][:, 0]))[:, 1]
    out["svdb865_S_beats_mean_p_af"] = float(p865[sv["y"][i] == 1].mean())
    print(out)
    save_booster(m.booster_, "models/af_lgbm.txt")
    Path("results/af_model.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
