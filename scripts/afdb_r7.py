"""Round-7 AFDB signal cache (development): deployed detector + S2 inputs on the 23 AFDB records with signals.

AFDB has rhythm labels (AFIB/AFL/N/J) but no beat types. Inside AF, S calls are false by the AAMI convention used
here (beats in AF are N or V); outside AF an S call cannot be judged. The AF model was trained on AFDB RR data, so
p_af here comes from a record-grouped 5-fold refit, never from a model that saw the record.
Writes data/cache/r7/afdb/<rec>.npz: s, feat, X (S2 LightGBM inputs), cnn, rhythm (1 = AF/AFL).
Usage: python -m scripts.afdb_r7
"""
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import wfdb
from sklearn.model_selection import GroupKFold

from rhythmcheck import data, dsp, features as F, model as M
from rhythmcheck.pipeline import Predictor
from scripts.train_af import AF, fit, load_afdb

OUT = Path("data/cache/r7/afdb")


def one(job):
    rec, booster_str = job
    import lightgbm as lgb
    pred = Predictor.load("models")
    pred.af = lgb.Booster(model_str=booster_str)
    r = wfdb.rdrecord(f"data/afdb/{rec}", channels=[0])
    a = wfdb.rdann(f"data/afdb/{rec}", "atr")
    sig = dsp.preprocess(r.p_signal[:, 0], r.fs)
    det = dsp.detect_beats(sig)
    w, f = F.extract(sig, det)
    X = pred.inputs(f, w)
    pc = pred.cnn.predict_proba(w, X[:, M.FEATURE_SETS[pred.cnn_side]])
    ch = [(s * data.FS / r.fs, n.strip("\x00 ").lstrip("(")) for s, n in zip(a.sample, a.aux_note) if n]
    k = np.searchsorted([c[0] for c in ch], det, "right") - 1
    rh = np.array([-1 if i < 0 else int(ch[i][1] in AF) for i in k], np.int8)
    np.savez(OUT / f"{rec}.npz", s=det, feat=f, X=X, cnn=pc.astype(np.float32), rhythm=rh)
    return rec, len(det), float((rh == 1).mean()), len(ch)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sums = dict(reversed(ln.split()) for ln in Path("data/afdb/dat_sums.txt").read_text().splitlines())
    recs = sorted(p.stem for p in Path("data/afdb").glob("*.dat")
                  if hashlib.sha256(p.read_bytes()).hexdigest() == sums[p.name])  # skips partial downloads
    X, y, g = load_afdb()
    jobs = []
    for tr, te in GroupKFold(5).split(X, y, g):
        s = fit(X[tr], y[tr]).booster_.model_to_string()
        jobs += [(r, s) for r in recs if int(r) in set(g[te]) and not (OUT / f"{r}.npz").exists()]
    with ProcessPoolExecutor(3) as ex:
        for o in ex.map(one, jobs):
            print(*o, flush=True)


if __name__ == "__main__":
    main()
