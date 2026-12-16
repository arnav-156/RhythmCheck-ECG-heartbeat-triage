"""Round-3 locked benchmarks: manifest (checksums, header facts, aggregate label coverage).

Writes benchmarks/r3_manifest.json. By protocol (project_memory/BENCHMARK_REGISTRY.md) it outputs
only database-level aggregates: beats per AAMI class, number of subjects containing each class,
rhythm labels present. No per-record class counts, no per-beat labels, no model output.

Usage: python -m scripts.benchmark_r3 manifest [edb|ltafdb ...]   (default: both; merges into the file)
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data

# edb records from one subject (PhysioNet edb 1.0.0 page). All other records: one subject each.
EDB_SAME_SUBJECT = [("e0118", "e0119", "e0120", "e0121", "e0122"), ("e0123", "e0124", "e0125", "e0126"),
                    ("e0129", "e0133"), ("e0136", "e0139"), ("e0147", "e0148"), ("e0154", "e0155"),
                    ("e0162", "e0163")]
BENCH = {"edb": Path("data/edb"), "ltafdb": Path("data/ltafdb")}
ELIGIBILITY = {"edb": {"S": (200, 8), "V": (1000, 15)}, "ltafdb": {"AF_records": 20}}


def subject_of(db, rec):
    if db == "edb":
        for g in EDB_SAME_SUBJECT:
            if rec in g:
                return g[0]
    return rec


def records(db):
    return (BENCH[db] / "RECORDS").read_text().split() if (BENCH[db] / "RECORDS").exists() else \
        sorted(p.stem for p in BENCH[db].glob("*.hea"))


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(db):
    root, recs = BENCH[db], records(db)
    files, heads, cls_beats, cls_subjects, rhythms, other = {}, {}, np.zeros(5, int), {}, Counter(), Counter()
    af_records = 0
    for rec in recs:
        for ext in ("hea", "dat", "atr"):
            p = root / f"{rec}.{ext}"
            files[p.name] = sha256(p) if p.exists() else None
        h = wfdb.rdheader(str(root / rec))
        subj = subject_of(db, rec)
        heads[rec] = {"subject": subj, "fs": h.fs, "minutes": round(h.sig_len / h.fs / 60, 1), "leads": h.sig_name,
                      "lead_used": next((l for l in ("MLII", "II") if l in h.sig_name), h.sig_name[0])}
        ann = wfdb.rdann(str(root / rec), "atr")
        rh, cur, has_af = Counter(), "", False
        for s, note in zip(ann.symbol, ann.aux_note):
            if s == "+" and note:
                cur = note.strip("\x00 ").lstrip("(")
                rhythms[cur] += 0  # register label name
            elif s in data.AAMI:
                c = data.AAMI[s]
                cls_beats[c] += 1
                cls_subjects.setdefault(c, set()).add(subj)
                rhythms[cur] += 1
                has_af |= cur in ("AFIB", "AFL")
            else:
                other[s] += 1
        af_records += has_af
    subjects = {v["subject"] for v in heads.values()}
    out = {
        "database": db, "physionet_version": "1.0.0", "records": len(recs), "subjects": len(subjects),
        "class_beats": dict(zip(data.CLASSES, cls_beats.tolist())),
        "class_subjects": {data.CLASSES[c]: len(s) for c, s in sorted(cls_subjects.items())},
        "rhythm_label_beats": dict(rhythms), "records_with_AF_beats": af_records,
        "non_AAMI_symbols": dict(other), "header": heads, "sha256": files,
    }
    cs = out["class_subjects"]
    if db == "edb":
        out["eligible"] = {k: bool(out["class_beats"][k] >= n and cs.get(k, 0) >= m)
                           for k, (n, m) in ELIGIBILITY["edb"].items()}
    else:
        out["eligible"] = {"AF": af_records >= ELIGIBILITY["ltafdb"]["AF_records"]}
    return out


def main(dbs):
    Path("benchmarks").mkdir(exist_ok=True)
    path = Path("benchmarks/r3_manifest.json")
    res = json.loads(path.read_text()) if path.exists() else {}
    new = {db: manifest(db) for db in dbs}
    res.update(new)
    path.write_text(json.dumps(res, indent=1))
    for db, m in new.items():
        print(db, {k: m[k] for k in ("records", "subjects", "class_beats", "class_subjects", "records_with_AF_beats",
                                     "eligible")})


if __name__ == "__main__":
    assert sys.argv[1:2] == ["manifest"], __doc__
    main(sys.argv[2:] or list(BENCH))
