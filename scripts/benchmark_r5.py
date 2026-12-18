"""Round-5 locked benchmark L5 (project_memory/ROUND5_PROTOCOL.md).

  L5-B  : MGH/MF Waveform DB 1.0.0 (250 patients; beat-level, `.ari` annotations), ODC-By 1.0
  L5-AF : SHDB-AF 1.0.1 (Japanese Holter; rhythm intervals at beat level in `.atr`, R peaks in `.qrs`), ODC-By 1.0

Steps (each step only after the previous one is committed):
  download : files + PhysioNet SHA256SUMS verification (annotation files are stored, NOT read)
  reserve  : benchmarks/r5_reservation.json = record lists, subject mapping, file checksums. Reads no labels.
  manifest : reads labels; caches per record in data/cache/l5/<db>/; writes aggregate-only
             benchmarks/r5_manifest.json (vocabulary, class counts, eligibility). Prints aggregates only.
  check    : label-free timebase/fiducial validity: app detector vs reference beat times (Se, +P).

Usage: python -m scripts.benchmark_r5 download|reserve|manifest|check
"""
import csv
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import subprocess

from scripts.benchmark_r4 import get, sha256, sums


def fetch(url, dest, want):
    """Resumable download (curl -C -) into dest.part, verified against the published SHA-256."""
    if dest.exists() and sha256(dest) == want:
        return "ok"
    tmp = dest.with_suffix(dest.suffix + ".part")
    for _ in range(3):
        subprocess.run(["curl", "-s", "-f", "-L", "-C", "-", "--retry", "20", "--retry-delay", "5",
                        "--retry-all-errors", "--speed-time", "120", "--speed-limit", "500", "-o", str(tmp), url])
        if tmp.exists() and sha256(tmp) == want:
            tmp.replace(dest)
            return "new"
    tmp.unlink(missing_ok=True)  # corrupt or stuck: start over on the next run
    raise RuntimeError(f"checksum mismatch: {dest}")

DBS = {"mghdb": ("https://physionet.org/files/mghdb/1.0.0/", Path("data/mghdb")),
       "shdb": ("https://physionet.org/files/shdb-af/1.0.1/", Path("data/shdb_af"))}
MIRROR = {"mghdb": "https://physionet-open.s3.amazonaws.com/mghdb/1.0.0/",
          "shdb": "https://physionet-open.s3.amazonaws.com/shdb-af/1.0.1/"}  # same files; checksums from physionet.org
CACHE = Path("data/cache/l5")
# Pre-registered harmonisation (ROUND5_PROTOCOL.md): standard WFDB beat codes -> AAMI, as for all training data.
AAMI = {**{s: 0 for s in "NLRej"}, **{s: 1 for s in "AaJS"}, **{s: 2 for s in "VE"}, "F": 3, **{s: 4 for s in "/fQ"}}
AF_RHYTHMS = ("AFIB", "AFL")


def _wanted(name, db):
    if db == "mghdb":
        return name.startswith("mgh") and name.split(".")[-1] in ("dat", "hea", "ari")
    return name.split(".")[-1] in ("dat", "hea", "atr", "qrs") or name in ("RECORDS.txt", "AdditionalData.csv")


def download(headers_only=False):
    for db, (url, root) in DBS.items():
        root.mkdir(parents=True, exist_ok=True)
        local = root / "SHA256SUMS.txt"  # saved at reservation time (committed hashes in r5_reservation.json)
        s = sums(local.read_text() if local.exists() else get(url + "SHA256SUMS.txt").decode())
        local.write_text("\n".join(f"{v} {k}" for k, v in s.items()))
        want = {k: v for k, v in s.items() if _wanted(k, db)}
        if headers_only:
            want = {k: v for k, v in want.items() if k.endswith((".hea", ".csv", ".txt"))}

        def one(k):
            try:
                return fetch(MIRROR[db] + k, root / k, want[k])
            except Exception as e:  # noqa: BLE001  (reported; rerun resumes by checksum)
                print("FAILED", db, k, e, flush=True)
                return "failed"
        with ThreadPoolExecutor(32) as ex:
            res = Counter(ex.map(one, sorted(want)))
        print(db, dict(res), flush=True)


def records(db):
    """From the published checksum list (annotation files need not be downloaded yet)."""
    names = {line.split()[1] for line in (DBS[db][1] / "SHA256SUMS.txt").read_text().splitlines() if line.strip()}
    ext = "ari" if db == "mghdb" else "atr"  # SHDB-AF: rhythm-annotated records only
    return sorted(n[:-4] for n in names if n.endswith("." + ext) and "/" not in n and (db != "mghdb" or n.startswith("mgh")))


def reserve():
    import wfdb
    out = {"created": "2026-12-18", "note": "Reserved before any label was read. Files verified against PhysioNet SHA256SUMS."}
    for db, (url, root) in DBS.items():
        s = dict(line.split()[::-1] for line in (root / "SHA256SUMS.txt").read_text().splitlines() if line.strip())
        recs = records(db)
        hdr = {r: wfdb.rdheader(str(root / r)) for r in recs}
        subj = {r: r for r in recs}
        if db == "shdb":  # subject mapping from the metadata table (no annotation content)
            with open(root / "AdditionalData.csv", newline="", encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            cols = rows[0].keys() if rows else []
            rid = next((c for c in cols if c.lower() in ("data_id", "record", "record_id", "recordid", "id", "file")), None)
            pid = next((c for c in cols if "patient" in c.lower() or "subject" in c.lower()), None)
            out["shdb_metadata_columns"] = list(cols)
            if rid and pid:
                m = {str(r[rid]).strip().zfill(3): str(r[pid]).strip() for r in rows}
                subj = {r: m.get(r, m.get(r.lstrip("0"), r)) for r in recs}
        out[db] = {"url": url, "records": recs, "subjects": subj, "n_records": len(recs), "n_subjects": len(set(subj.values())),
                   "fs": dict(Counter(int(h.fs) for h in hdr.values())), "sig_names": dict(Counter(tuple(h.sig_name) for h in hdr.values()).most_common(5)),
                   "minutes_total": round(sum(h.sig_len / h.fs for h in hdr.values()) / 60),
                   "sha256": {k: v for k, v in s.items() if k.split(".")[0] in recs}}
        out[db]["sig_names"] = {"|".join(k): v for k, v in out[db]["sig_names"].items()}
    Path("benchmarks").mkdir(exist_ok=True)
    Path("benchmarks/r5_reservation.json").write_text(json.dumps(out, indent=1))
    print({db: {k: out[db][k] for k in ("n_records", "n_subjects", "fs", "sig_names", "minutes_total")} for db in DBS})


def lead_index(sig_name):
    """App rule (MLII, else II, else channel 0), extended to MGH lead naming ('ECG lead II')."""
    names = [n.upper().replace("ECG", "").replace("LEAD", "").strip() for n in sig_name]
    for want in ("MLII", "II"):
        if want in names:
            return names.index(want)
    return 0


def _readable(root, r):
    """A-L5LEN: some MGH/MF headers give signal length 0. The length is inferred from the format-212 file
    size (1.5 bytes per sample per channel); header + .dat are copied with the corrected length into
    data/cache/l5/hdrfix/ and read by wfdb's own decoder. Format handling only; annotations untouched."""
    import shutil
    import wfdb
    hdr = wfdb.rdheader(str(root / r))
    if hdr.sig_len:
        return root / r
    fix = CACHE / "hdrfix"
    fix.mkdir(parents=True, exist_ok=True)
    n = int((root / hdr.file_name[0]).stat().st_size // (1.5 * hdr.n_sig))
    lines = (root / f"{r}.hea").read_text().splitlines()
    f = lines[0].split()
    f[3] = str(n)  # record line: name n_sig fs sig_len [time date]
    (fix / f"{r}.hea").write_text("\n".join([" ".join(f)] + lines[1:]) + "\n")
    shutil.copy2(root / hdr.file_name[0], fix / hdr.file_name[0])
    return fix / r


def manifest():
    import wfdb
    res = json.loads(Path("benchmarks/r5_reservation.json").read_text())
    out = {"label_mapping": "pre-registered WFDB->AAMI (N,L,R,e,j->N; A,a,J,S->S; V,E->V; F->F; /,f,Q->Q); others excluded and counted"}
    for db in DBS:
        root, cdir = DBS[db][1], CACHE / db
        cdir.mkdir(parents=True, exist_ok=True)
        vocab, rh_vocab, cls_beats, cls_subj, af_beats, af_subj, n_beats = Counter(), Counter(), np.zeros(5, int), {}, 0, Counter(), 0
        for r in res[db]["records"]:
            rec = wfdb.rdrecord(str(_readable(root, r)))
            ch = lead_index(rec.sig_name)
            subj = res[db]["subjects"][r]
            if db == "mghdb":
                ann = wfdb.rdann(str(root / r), "ari")
                vocab.update(ann.symbol)
                keep = [i for i, s in enumerate(ann.symbol) if s in AAMI]
                samples = np.asarray(ann.sample)[keep]
                y = np.array([AAMI[ann.symbol[i]] for i in keep], int)
                af = np.zeros(len(y), bool)
                cls_beats += np.bincount(y, minlength=5)
                for c in np.unique(y):
                    cls_subj.setdefault(int(c), set()).add(subj)
            else:
                ann = wfdb.rdann(str(root / r), "atr")
                qrs = wfdb.rdann(str(root / r), "qrs")
                samples = np.asarray(qrs.sample)
                # rhythm in force at each R peak, from the '(XXX' aux marks
                marks = [(s, a.strip("\x00 ").lstrip("(").upper()) for s, a in zip(ann.sample, ann.aux_note) if a and a.strip("\x00 ").startswith("(")]
                rh_vocab.update(m for _, m in marks)
                ms = np.array([m[0] for m in marks], int)
                idx = np.searchsorted(ms, samples, side="right") - 1
                lab = np.array([marks[i][1] if i >= 0 else "" for i in idx])
                af = np.isin(lab, AF_RHYTHMS)
                y = np.full(len(samples), -1, int)  # no beat classes in SHDB-AF
                af_beats += int(af.sum()); af_subj[subj] += int(af.sum())
            n_beats += len(samples)
            np.savez(cdir / f"{r}.npz", sig=rec.p_signal[:, ch].astype(np.float32), fs=rec.fs, lead=rec.sig_name[ch],
                     samples=samples, y=y, af=af, subject=subj, record=r)
        d = {"beats": n_beats}
        if db == "mghdb":
            d.update({"symbol_vocabulary": dict(vocab), "class_beats": dict(zip("NSVFQ", cls_beats.tolist())),
                      "class_subjects": {"NSVFQ"[c]: len(s) for c, s in sorted(cls_subj.items())}})
            d["eligibility"] = {"S": bool(cls_beats[1] >= 500 and len(cls_subj.get(1, ())) >= 15),
                                "V": bool(cls_beats[2] >= 1000 and len(cls_subj.get(2, ())) >= 20)}
        else:
            d.update({"rhythm_vocabulary": dict(rh_vocab), "af_beats": af_beats,
                      "af_subjects_ge100": sum(v >= 100 for v in af_subj.values())})
            d["eligibility"] = {"AF": d["af_subjects_ge100"] >= 20}
        out[db] = d
    Path("benchmarks/r5_manifest.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def check():
    """Label-free: pooled detector Se/+P against reference beat times (0.15 s). Pre-declared: Se >= 0.99."""
    from rhythmcheck import data, dsp, metrics
    out = {}
    for db in DBS:
        n_ref = n_det = n_hit = 0
        low = 0
        for p in sorted((CACHE / db).glob("*.npz")):
            z = np.load(p)
            fs = float(z["fs"])
            sig = dsp.preprocess(np.nan_to_num(z["sig"].astype(np.float32)), fs)  # as final_eval_r5
            ref = np.clip(np.round(z["samples"] * data.FS / fs).astype(int), 0, len(sig) - 1)
            det = dsp.detect_beats(sig)
            ri, _ = metrics.match_peaks(ref, det, int(0.15 * data.FS)) if len(det) and len(ref) else ([], [])
            n_ref += len(ref); n_det += len(det); n_hit += len(ri)
            low += int(len(ri) < 0.9 * max(1, len(ref)))
        out[db] = {"detector_se": n_hit / max(1, n_ref), "detector_ppv": n_hit / max(1, n_det), "records_se_lt_0.9": low,
                   "valid": n_hit / max(1, n_ref) >= 0.99}
    Path("benchmarks/r5_timebase_check.json").write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    if sys.argv[1] == "headers":
        download(headers_only=True)
    else:
        {"download": download, "reserve": reserve, "manifest": manifest, "check": check}[sys.argv[1]]()
