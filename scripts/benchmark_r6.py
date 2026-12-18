"""Round-6 locked benchmark L6 (project_memory/ROUND6_PROTOCOL.md).

  L6-B  : Icentia11k 1.0 (CardioSTAT single-lead chest wearable, 250 Hz, Ontario). Seeded random sample of
          800 patients x 1 seeded random ~70-min segment. Beat-level N/S/V(/Q) and AFIB/AFL rhythm. CC BY-NC-SA 4.0.
  L6-AF : CPSC 2021 1.0.0 (Holter / wearable, lead I+II, 200 Hz, 105 subjects, paroxysmal/persistent AF). Rhythm-level.
          CC BY 4.0.

Steps (each committed before the next):
  select   : seeded selection from the published file lists (no annotation read) -> benchmarks/r6_selection.json
  download : files verified against PhysioNet SHA256SUMS (annotations stored, not read)
  reserve  : benchmarks/r6_reservation.json: records, subjects, headers, checksums. Reads no labels.
  gate     : detector-validity gate on reference beat POSITIONS (beats not labelled Q-class), frozen criteria
             G1-G4 -> benchmarks/r6_validity.json. Reads no class counts and runs no model.
  manifest : only for components that pass: reads labels, writes aggregate vocabulary/counts/eligibility
             (benchmarks/r6_manifest.json) and per-record annotation caches (data/cache/l6/<db>/, no signal).

Usage: python -m scripts.benchmark_r6 select|download|reserve|gate|manifest
"""
import json
import random
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from scripts.benchmark_r4 import sha256, sums
from scripts.benchmark_r5 import fetch, lead_index

SEED, N_PATIENTS = 20261219, 800
DBS = {"icentia": ("https://physionet-open.s3.amazonaws.com/icentia11k-continuous-ecg/1.0/", Path("data/icentia11k")),
       "cpsc": ("https://physionet-open.s3.amazonaws.com/cpsc2021/1.0.0/", Path("data/cpsc2021"))}
CACHE = Path("data/cache/l6")
SEL = Path("benchmarks/r6_selection.json")
# Pre-registered harmonisation: WFDB beat codes -> AAMI (as all earlier rounds). Icentia uses N, S, V, Q.
AAMI = {**{s: 0 for s in "NLRej"}, **{s: 1 for s in "AaJS"}, **{s: 2 for s in "VE"}, "F": 3, **{s: 4 for s in "/fQ"}}
AF_RHYTHMS = ("AFIB", "AFL")
GATE_EXCLUDE = set("/fQ")  # AAMI Q class: outside the evaluation population (S/V metrics exclude Q)
TOL_S = 0.15


def _sums(db):
    return sums((DBS[db][1] / "SHA256SUMS.txt").read_text())


def subject(db, rec):
    """Icentia: patient id from the path (p00/p00123/p00123_s07 -> p00123). CPSC: data_<n>_<seg> -> <n>
    (105 distinct numbers over Training_set_I and II, matching the 105 subjects on the dataset page)."""
    name = rec.split("/")[-1]
    return name.split("_")[0] if db == "icentia" else "cpsc" + name.split("_")[1]


def select():
    s = _sums("icentia")
    segs = {}
    for k in s:
        if k.endswith(".atr"):
            segs.setdefault(k.split("/")[1], []).append(k[:-4])
    pats = sorted(segs)
    rng = random.Random(SEED)
    chosen = sorted(rng.sample(pats, N_PATIENTS))
    ic = {p: random.Random(f"{SEED}-{p}").choice(sorted(segs[p])) for p in chosen}
    c = _sums("cpsc")
    cp = sorted(k[:-4] for k in c if k.endswith(".atr") and (k[:-4] + ".dat") in c and (k[:-4] + ".hea") in c)
    out = {"seed": SEED, "rule": f"random.Random({SEED}).sample(sorted patients with annotated segments, {N_PATIENTS}); "
           f"segment = random.Random('{SEED}-<patient>').choice(sorted segments). CPSC: every record with .dat/.hea/.atr.",
           "icentia_patients_available": len(pats), "icentia": [ic[p] for p in chosen], "cpsc": cp}
    SEL.write_text(json.dumps(out, indent=1))
    print({"icentia": len(out["icentia"]), "cpsc": len(cp), "icentia_patients_available": len(pats)})


def download():
    sel = json.loads(SEL.read_text())
    for db, (url, root) in DBS.items():
        s = _sums(db)
        want = {f"{r}.{e}": s[f"{r}.{e}"] for r in sel[db] for e in ("hea", "dat", "atr")}

        def one(k):
            dest = root / k
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                return fetch(url + k, dest, want[k])
            except Exception as e:  # noqa: BLE001  (reported; rerun resumes by checksum)
                print("FAILED", db, k, e, flush=True)
                return "failed"
        with ThreadPoolExecutor(24) as ex:
            print(db, dict(Counter(ex.map(one, sorted(want)))), flush=True)


def reserve():
    import wfdb
    sel = json.loads(SEL.read_text())
    out = {"created": "2026-12-19", "selection": str(SEL),
           "note": "Reserved before any label was read. Files verified against the PhysioNet SHA256SUMS."}
    for db, (url, root) in DBS.items():
        s = _sums(db)
        recs = sel[db]
        hdr = {r: wfdb.rdheader(str(root / r)) for r in recs}
        subj = {r: subject(db, r) for r in recs}
        out[db] = {"url": url, "n_records": len(recs), "n_subjects": len(set(subj.values())), "subjects": subj,
                   "fs": dict(Counter(int(h.fs) for h in hdr.values())),
                   "sig_names": {"|".join(k): v for k, v in Counter(tuple(h.sig_name) for h in hdr.values()).most_common(5)},
                   "minutes_total": round(sum(h.sig_len / h.fs for h in hdr.values()) / 60),
                   "sha256": {f"{r}.{e}": s[f"{r}.{e}"] for r in recs for e in ("hea", "dat", "atr")}}
    Path("benchmarks/r6_reservation.json").write_text(json.dumps(out, indent=1))
    print({db: {k: out[db][k] for k in ("n_records", "n_subjects", "fs", "sig_names", "minutes_total")} for db in DBS})


def _signal(db, rec):
    import wfdb
    r = wfdb.rdrecord(str(DBS[db][1] / rec))
    ch = lead_index(r.sig_name)
    return r.p_signal[:, ch].astype(np.float32), float(r.fs), r.sig_name[ch]


def _gate_one(args):
    """Positions only: reference beats = beat annotations outside the AAMI Q class."""
    import wfdb
    from rhythmcheck import data, dsp, metrics
    db, rec = args
    sig, fs, _ = _signal(db, rec)
    ann = wfdb.rdann(str(DBS[db][1] / rec), "atr")
    beat = np.array([s in AAMI for s in ann.symbol], bool)
    keep = beat & ~np.isin(ann.symbol, list(GATE_EXCLUDE))
    s = dsp.preprocess(sig, fs)
    det = dsp.detect_beats(s)
    out = {"rec": rec, "subject": subject(db, rec), "n_det": int(len(det))}
    for name, m in (("eval", keep), ("all", beat)):
        ref = np.clip(np.round(np.asarray(ann.sample)[m] * data.FS / fs).astype(int), 0, len(s) - 1)
        ri, di = metrics.match_peaks(ref, det, int(TOL_S * data.FS))
        out[name] = {"n_ref": int(len(ref)), "n_hit": int(len(ri))}
        if name == "eval":
            off = (det[di] - ref[ri]) / data.FS * 1000 if len(ri) else np.array([np.nan])
            out["offset_median_ms"] = float(np.median(off))
            out["offset_abs_p90_ms"] = float(np.percentile(np.abs(off), 90))
    return out


def gate():
    """Frozen criteria (ROUND6_PROTOCOL.md), per component:
       G1 pooled Se >= 0.99; G2 >= 90 % of records Se >= 0.95; G3 >= 90 % of subjects Se >= 0.95;
       G4 >= 95 % of records with |median signed offset| <= 50 ms. +P descriptive."""
    sel = json.loads(SEL.read_text())
    res = {}
    for db in DBS:
        with ThreadPoolExecutor(4) as ex:  # wfdb + numpy release the GIL for most of the work
            rows = list(ex.map(_gate_one, [(db, r) for r in sel[db]]))
        n_ref = sum(r["eval"]["n_ref"] for r in rows)
        n_hit = sum(r["eval"]["n_hit"] for r in rows)
        n_det = sum(r["n_det"] for r in rows)
        se_rec = np.array([r["eval"]["n_hit"] / max(1, r["eval"]["n_ref"]) for r in rows if r["eval"]["n_ref"]])
        by_s = {}
        for r in rows:
            a = by_s.setdefault(r["subject"], [0, 0])
            a[0] += r["eval"]["n_hit"]; a[1] += r["eval"]["n_ref"]
        se_sub = np.array([h / n for h, n in by_s.values() if n])
        off = np.array([r["offset_median_ms"] for r in rows if np.isfinite(r["offset_median_ms"])])
        g = {"G1_pooled_se": n_hit / max(1, n_ref), "G2_frac_records_se_ge_0.95": float((se_rec >= 0.95).mean()),
             "G3_frac_subjects_se_ge_0.95": float((se_sub >= 0.95).mean()),
             "G4_frac_records_abs_offset_le_50ms": float((np.abs(off) <= 50).mean())}
        g["pass"] = {"G1": g["G1_pooled_se"] >= 0.99, "G2": g["G2_frac_records_se_ge_0.95"] >= 0.90,
                     "G3": g["G3_frac_subjects_se_ge_0.95"] >= 0.90, "G4": g["G4_frac_records_abs_offset_le_50ms"] >= 0.95}
        g["valid"] = all(g["pass"].values())
        g["descriptive"] = {"pooled_ppv": n_hit / max(1, n_det),
                            "pooled_se_all_beats": sum(r["all"]["n_hit"] for r in rows) / max(1, sum(r["all"]["n_ref"] for r in rows)),
                            "records": len(rows), "subjects": len(by_s), "ref_beats_eval": n_ref,
                            "offset_median_ms_p5_p50_p95": np.percentile(off, [5, 50, 95]).round(1).tolist(),
                            "records_se_lt_0.9": int((se_rec < 0.9).sum())}
        g["per_record"] = rows
        res[db] = g
        print(db, {k: v for k, v in g.items() if k != "per_record"}, flush=True)
    Path("benchmarks/r6_validity.json").write_text(json.dumps(res, indent=1))


def manifest():
    import wfdb
    val = json.loads(Path("benchmarks/r6_validity.json").read_text())
    sel = json.loads(SEL.read_text())
    out = {"label_mapping": "pre-registered WFDB->AAMI (N,L,R,e,j->N; A,a,J,S->S; V,E->V; F->F; /,f,Q->Q); "
           "non-beat codes excluded and counted"}
    for db in DBS:
        if not val[db]["valid"]:
            out[db] = {"status": "unusable: failed the validity gate; labels not read"}
            continue
        cdir = CACHE / db
        cdir.mkdir(parents=True, exist_ok=True)
        vocab, rh, cls, cls_subj, af_subj = Counter(), Counter(), np.zeros(5, int), {}, Counter()
        n_beats = af_beats = 0
        for rec in sel[db]:
            ann = wfdb.rdann(str(DBS[db][1] / rec), "atr")
            hdr = wfdb.rdheader(str(DBS[db][1] / rec))
            sym, smp = list(ann.symbol), np.asarray(ann.sample)
            vocab.update(sym)
            marks = [(s, a.strip("\x00 ").lstrip("(").upper()) for s, a in zip(smp, ann.aux_note)
                     if a and a.strip("\x00 ").startswith("(")]
            rh.update(m for _, m in marks)
            keep = np.array([s in AAMI for s in sym], bool)
            samples, y = smp[keep], np.array([AAMI[s] for s, k in zip(sym, keep) if k], int)
            ms = np.array([m[0] for m in marks], int)
            idx = np.searchsorted(ms, samples, side="right") - 1 if len(ms) else np.full(len(samples), -1)
            af = np.array([marks[i][1] in AF_RHYTHMS if i >= 0 else False for i in idx], bool)
            subj = subject(db, rec)
            cls += np.bincount(y, minlength=5)
            for c in np.unique(y):
                cls_subj.setdefault(int(c), set()).add(subj)
            af_subj[subj] += int(af.sum())
            n_beats += len(y); af_beats += int(af.sum())
            np.savez(cdir / (rec.replace("/", "__") + ".npz"), samples=samples, y=y, af=af, subject=subj, record=rec,
                     fs=hdr.fs)
        d = {"beats": n_beats, "symbol_vocabulary": dict(vocab), "rhythm_vocabulary": dict(rh),
             "class_beats": dict(zip("NSVFQ", cls.tolist())),
             "class_subjects": {"NSVFQ"[c]: len(s) for c, s in sorted(cls_subj.items())},
             "af_beats": af_beats, "af_subjects_ge100": sum(v >= 100 for v in af_subj.values())}
        d["eligibility"] = {"S": bool(cls[1] >= 500 and len(cls_subj.get(1, ())) >= 15),
                            "V": bool(cls[2] >= 1000 and len(cls_subj.get(2, ())) >= 20),
                            "AF": d["af_subjects_ge100"] >= 20}
        out[db] = d
    Path("benchmarks/r6_manifest.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"select": select, "download": download, "reserve": reserve, "gate": gate, "manifest": manifest}[sys.argv[1]]()
