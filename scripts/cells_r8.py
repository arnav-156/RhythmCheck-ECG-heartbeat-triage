"""Round-8 development cells: validity measurements per 10-s window for CORE (clean and injected), NH, LONG and AFDB.
Usage: python -m scripts.cells_r8 core|nh|long|afdb -> data/cache/r8/cells_<set>.npz"""
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from rhythmcheck import data, dsp, validity as Q
from scripts.corrupt_r8 import LOW, NO_ECG, corrupt

C8 = Path("data/cache/r8")
SVDB = [int(p.stem) for p in sorted(Path("data/svdb").glob("*.hea"))]
NATURAL = {"dead": {"04048": [(35140, 1e9)], "06453": [(33210, 1e9)], "08455": [(36760, 36820)], "14149": [(83510, 1e9)]},
           "low": {"05091": [(14900, 15030), (16450, 16750), (16760, 17000)], "05121": [(14550, 14670), (14870, 14980)]}}


def cells(raw, fs, ref_t=None, ref_y=None):
    """Features per cell plus reference-beat counts [N, S, V, F, Q] per cell."""
    s = dsp.preprocess(raw, fs)
    cen, F = Q.cell_features(s, dsp.detect_beats(s))
    n = np.zeros((len(cen), 5), np.int32)
    if ref_t is not None and len(ref_t):
        np.add.at(n, (np.minimum((ref_t / Q.HOP_S).astype(int), len(cen) - 1), ref_y), 1)
    return cen / data.FS, F, n


def _core(job):
    db, rec = job
    raw, fs, _, smp, y, _ = data.load_annotated(Path("data") / ("mitdb" if db == 0 else "svdb") / str(rec))
    out = [("clean", *cells(raw, fs, smp / fs, y))]
    m = raw[:int(600 * fs)]
    for kind in (*NO_ECG, *LOW, "whole_residue"):
        a, b = (0, len(m)) if kind == "whole_residue" else (int(240 * fs), int(420 * fs))
        x = corrupt(m, fs, "off_residue" if kind == "whole_residue" else kind, a, b, np.random.default_rng(int(rec)))
        t, F, n = cells(x, fs)
        n[:, 0] = np.where((t > a / fs + 1) & (t < b / fs - 1), -1, np.where((t < a / fs - 5) | (t > b / fs + 5), 0, -9))  # -1 dead, 0 readable, -9 mixed
        out.append((kind, t, F, n))
    return rec, out


def core():
    jobs = [(0, r) for r in data.DS1] + [(1, r) for r in SVDB]
    col = [[] for _ in range(5)]
    with ProcessPoolExecutor(4) as ex:
        for rec, out in ex.map(_core, jobs):
            for kind, t, F, n in out:
                for c, v in zip(col, (np.full(len(t), rec), np.full(len(t), kind), t, F, n)):
                    c.append(v)
    np.savez(C8 / "cells_core.npz", **dict(zip(("rec", "kind", "t", "F", "n"), map(np.concatenate, col))))


def _nh(sub):
    import wfdb
    from scripts.devext_r4 import NH_ROOT, QUAL
    out = []
    for p in sorted(NH_ROOT.glob(f"{sub}-*.hea")):
        r = wfdb.rdrecord(str(p.with_suffix(""))); a = wfdb.rdann(str(p.with_suffix("")), "atr")
        code = {"N": 0, "A": 1, "V": 2}; k = [i for i, s in enumerate(a.symbol) if s in code]
        t, F, n = cells(r.p_signal[:, 0].astype(np.float32), r.fs, np.asarray(a.sample)[k] / r.fs + 0.05, np.array([code[a.symbol[i]] for i in k], int))
        q = QUAL[re.search(r"CLASS:(\w+)", " ".join(r.comments)).group(1)]
        out.append((np.full(len(t), int(sub)), np.full(len(t), int(p.stem.replace("-", ""))), np.full(len(t), q), t, F, n))
    return out


def nh():
    subs = sorted({p.name.split("-")[0] for p in Path("data/nhdb/wfdb_files").glob("*.hea")})
    with ProcessPoolExecutor(4) as ex:
        rows = [x for o in ex.map(_nh, subs, chunksize=4) for x in o]
    np.savez(C8 / "cells_nh.npz", **dict(zip(("rec", "strip", "q", "t", "F", "n"), map(np.concatenate, zip(*rows)))))


def _long(p):
    raw, fs, _, smp, y, _ = data.load_annotated(Path(p))
    t, F, n = cells(raw, fs, smp / fs, y)
    return np.full(len(t), int(Path(p).name)), t, F, n


def _af(p):
    import wfdb
    r = wfdb.rdrecord(p, channels=[0])
    t, F, n = cells(np.nan_to_num(r.p_signal[:, 0]), r.fs)
    return np.full(len(t), int(Path(p).name)), t, F, n


def many(name, fn, paths, w):
    with ProcessPoolExecutor(w) as ex:
        rows = list(ex.map(fn, paths))
    np.savez(C8 / f"cells_{name}.npz", **dict(zip(("rec", "t", "F", "n"), map(np.concatenate, zip(*rows)))))


if __name__ == "__main__":
    t0 = time.time()
    {"core": core, "nh": nh, "long": lambda: many("long", _long, [str(p.with_suffix("")) for p in sorted(Path("data/ltdb").glob("*.hea"))], 2),
     "afdb": lambda: many("afdb", _af, [str(p.with_suffix("")) for p in sorted(Path("data/afdb").glob("*.dat"))], 3)}[sys.argv[1]]()
    print(sys.argv[1], round(time.time() - t0), "s")
