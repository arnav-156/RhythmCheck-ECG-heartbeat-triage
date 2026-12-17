"""Round-4 development-external strata (project_memory/ROUND4_PROTOCOL.md): NH (Noise Holter DB strips)
and LONG (ltdb, 14-22 h). Builds per-unit caches of reference beats and app-detector beats, so that any
model can be scored in reference-beat and end-to-end mode without re-reading signals.

Cache per unit (NH: one subject; LONG: one record) in data/cache/devext/<db>/<unit>.npz:
  ref_wave (f16), ref_feat, ref_s (360 Hz sample), sym (0 N, 1 A/S, 2 V, 3 F, 4 Q), strip, af, qual
  det_wave (f16), det_feat, det_s, det_strip, match_ref, match_det  (matched within 0.15 s, per strip)
NH: sym 1 is the raw 'A' symbol, which the A-NH amendment excludes from class metrics.

Usage: python -m scripts.devext_r4 build nh|long
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data, dsp, features, metrics

OUT = Path("data/cache/devext")
NH_ROOT, LONG_ROOT = Path("data/nhdb/wfdb_files"), Path("data/ltdb")
QUAL = {"Clean": 0, "N1": 1, "N2": 2}
TOL = int(0.15 * data.FS)


def _process(raw, fs, samples, sym, strip_id, af, qual):
    sig = dsp.preprocess(raw, fs)
    s360 = np.clip((samples * data.FS / fs).round().astype(int), 0, len(sig) - 1)
    out = {"ref_s": s360, "sym": sym.astype(np.int8), "strip": np.full(len(sym), strip_id, np.int32),
           "af": af.astype(bool), "qual": np.full(len(sym), qual, np.int8)}
    if len(s360):
        w, f = features.extract(sig, dsp.refine_peaks(sig, s360))
    else:
        w, f = np.zeros((0, features.WIN), np.float32), np.zeros((0, len(features.FEATURE_NAMES)), np.float32)
    out["ref_wave"], out["ref_feat"] = w.astype(np.float16), f.astype(np.float32)
    det = dsp.detect_beats(sig)
    if len(det):
        w2, f2 = features.extract(sig, det)
    else:
        w2, f2 = np.zeros((0, features.WIN), np.float32), np.zeros((0, len(features.FEATURE_NAMES)), np.float32)
    ri, di = metrics.match_peaks(s360, det, TOL) if len(det) and len(s360) else (np.zeros(0, int), np.zeros(0, int))
    out.update({"det_s": det.astype(np.int64), "det_strip": np.full(len(det), strip_id, np.int32),
                "det_wave": w2.astype(np.float16), "det_feat": f2.astype(np.float32),
                "match_ref": np.asarray(ri, np.int64), "match_det": np.asarray(di, np.int64)})
    return out


def _merge(chunks):
    """Concatenate strips of a unit; shift match indices to unit-level positions."""
    o, nr, nd = defaultdict(list), 0, 0
    for c in chunks:
        for k, v in c.items():
            o[k].append(v + (nr if k == "match_ref" else nd if k == "match_det" else 0))
        nr += len(c["sym"]); nd += len(c["det_s"])
    return {k: np.concatenate(v) for k, v in o.items()}


def build_nh():
    root, by_subj = NH_ROOT, defaultdict(list)
    for h in sorted(root.glob("*.hea")):
        by_subj[h.stem.split("-")[0]].append(h.stem)
    (OUT / "nh").mkdir(parents=True, exist_ok=True)
    code = {"N": 0, "A": 1, "V": 2}
    for subj, strips in by_subj.items():
        chunks = []
        for st in strips:
            hdr = wfdb.rdheader(str(root / st))
            c = " ".join(hdr.comments)
            qual = QUAL[re.search(r"CLASS:(\w+)", c).group(1)]
            af_strip = "A. Fib." in c
            r = wfdb.rdrecord(str(root / st))
            ann = wfdb.rdann(str(root / st), "atr")
            keep = [i for i, s in enumerate(ann.symbol) if s in code]
            samples = np.asarray(ann.sample, int)[keep]
            sym = np.array([code[ann.symbol[i]] for i in keep], int)
            # beat-level AF: strip event says A. Fib. and the beat's aux note (rhythm) says A. Fib. or is empty
            af = np.array([af_strip and ("A. Fib." in ann.aux_note[i] or ann.aux_note[i].strip() == "") for i in keep], bool)
            chunks.append(_process(r.p_signal[:, 0].astype(np.float32), r.fs, samples, sym, int(st.replace("-", "")), af, qual))
        np.savez_compressed(OUT / "nh" / f"{subj}.npz", **_merge(chunks))
        print("nh", subj, len(strips), flush=True)


def build_long():
    (OUT / "long").mkdir(parents=True, exist_ok=True)
    for rec in (LONG_ROOT / "RECORDS").read_text().split() if (LONG_ROOT / "RECORDS").exists() else sorted(p.stem for p in LONG_ROOT.glob("*.hea")):
        raw, fs, lead, samples, y, rhythm = data.load_annotated(LONG_ROOT / rec)
        af = np.isin(rhythm, ["AFIB", "AFL"])
        o = _process(raw, fs, samples, y, int(rec), af, 0)
        np.savez_compressed(OUT / "long" / f"{rec}.npz", **o)
        print("long", rec, lead, fs, len(y), np.bincount(y, minlength=5).tolist(), flush=True)


def load(db):
    """All units of a stratum: dict of arrays plus 'unit' (subject/record id per beat)."""
    res = []
    for p in sorted((OUT / db).glob("*.npz")):
        d = dict(np.load(p))
        d["unit"] = np.full(len(d["sym"]), int(p.stem), np.int32)
        d["det_unit"] = np.full(len(d["det_s"]), int(p.stem), np.int32)
        res.append(d)
    return _merge_units(res)


def _merge_units(units):
    o, nr, nd = defaultdict(list), 0, 0
    for c in units:
        for k, v in c.items():
            o[k].append(v + (nr if k == "match_ref" else nd if k == "match_det" else 0))
        nr += len(c["sym"]); nd += len(c["det_s"])
    return {k: np.concatenate(v) for k, v in o.items()}


if __name__ == "__main__":
    assert sys.argv[1] == "build"
    {"nh": build_nh, "long": build_long}[sys.argv[2]]()
