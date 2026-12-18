"""Round-4 locked benchmark L4 (VitalDB Arrhythmia + VitalDB lead II): download, cache and aggregate manifest.

Protocol: project_memory/ROUND4_PROTOCOL.md. The manifest holds only database-level aggregates
(beats per class, subjects per class, AF subjects, exclusions, code strings, checksums, window lengths).
No per-case class count, no per-beat label and no model output is printed or written.

Usage:
  python -m scripts.benchmark_r4 download   # annotation package + matching .vital files, SHA-256 checked
  python -m scripts.benchmark_r4 manifest   # builds data/cache/l4/<case>.npz and benchmarks/r4_manifest.json
"""
import csv
import hashlib
import io
import json
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ARR = "https://physionet.org/files/vitaldb-arrhythmia/1.0.0/"
VDB = "https://physionet.org/files/vitaldb/1.0.0/"
VDB_S3 = "https://physionet-open.s3.amazonaws.com/vitaldb/1.0.0/"  # PhysioNet's own redirect target
ROOT_A, ROOT_V, CACHE = Path("data/vitaldb_arr"), Path("data/vitaldb"), Path("data/cache/l4")
FS, MARGIN, TRACK = 500, 60.0, "SNUADC/ECG_II"
# Protocol mapping: Normal -> N, Supraventricular -> S, Ventricular -> V, Unclassifiable -> Q (no F class)
CODE = {"n": 0, "normal": 0, "s": 1, "supraventricular": 1, "v": 2, "ventricular": 2,
        "q": 4, "u": 4, "unclassifiable": 4}
CLASSES = ["N", "S", "V", "F", "Q"]


def get(url, retries=6):
    for a in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return r.read()
        except Exception as e:  # flaky network: back off
            print(f"  {url} attempt {a}: {e}", flush=True)
            time.sleep(min(2 ** a, 30))
    raise RuntimeError(url)


def sums(text):
    return {ln.split()[1]: ln.split()[0] for ln in text.splitlines() if len(ln.split()) == 2}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def fetch(url, dest, want):
    if dest.exists() and sha256(dest) == want:
        return "ok"
    b = get(url)
    if hashlib.sha256(b).hexdigest() != want:
        b = get(url)  # one retry on a corrupt transfer
        assert hashlib.sha256(b).hexdigest() == want, dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(b)
    tmp.replace(dest)
    return "new"


def cases():
    return sorted(int(p.stem.rsplit("_", 1)[1]) for p in (ROOT_A / "Annotation_Files").glob("Annotation_file_*.csv"))


def download():
    sa = sums(get(ARR + "SHA256SUMS.txt").decode())
    (ROOT_A).mkdir(parents=True, exist_ok=True)
    (ROOT_A / "SHA256SUMS.txt").write_text("\n".join(f"{v} {k}" for k, v in sa.items()))
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda k: fetch(ARR + k, ROOT_A / k, sa[k]), list(sa)))
    sv = sums(get(VDB + "SHA256SUMS.txt").decode())
    ROOT_V.mkdir(parents=True, exist_ok=True)
    (ROOT_V / "SHA256SUMS.txt").write_text("\n".join(f"{v} {k}" for k, v in sv.items()))
    fetch(VDB + "clinical_data.csv", ROOT_V / "clinical_data.csv", sv["clinical_data.csv"])
    names = [f"vital_files/{c:04d}.vital" for c in cases()]
    missing = [n for n in names if n not in sv]
    print("cases", len(names), "vital files not on PhysioNet:", missing, flush=True)
    done = Counter()

    def one(n):
        try:
            return fetch(VDB_S3 + n, ROOT_V / n, sv[n])
        except Exception as e:  # keep going; a rerun resumes (finished files are checksum-skipped)
            print("FAILED", n, e, flush=True)
            return "failed"
    with ThreadPoolExecutor(6) as ex:
        for i, r in enumerate(ex.map(one, [n for n in names if n in sv])):
            done[r] += 1
            if i % 25 == 0:
                print(i, dict(done), flush=True)
    print("download complete", dict(done))


def read_ann(case):
    with open(ROOT_A / "Annotation_Files" / f"Annotation_file_{case}.csv", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fill_nan(x, fs):
    """Protocol: interpolate NaN gaps <= 0.5 s, set longer gaps to 0. Returns signal and NaN mask."""
    bad = ~np.isfinite(x)
    if not bad.any():
        return x, bad
    y = x.copy()
    idx = np.flatnonzero(bad)
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    good = np.flatnonzero(~bad)
    for r in runs:
        if len(r) <= 0.5 * fs and len(good) and r[0] > 0 and r[-1] < len(x) - 1:
            y[r] = np.interp(r, good, x[good])
        else:
            y[r] = 0.0
    return y, bad


def map_beat(bt, rl):
    """Amendment A-L4MAP: (harmonised class, published class, in AF) or None for an unmapped code.
    AF = rhythm label AFIB/AFL (AF + flutter). AAMI: AF-conducted beats are N (VitalDB labels them S)."""
    c = CODE.get(bt.lower())
    if c is None:
        return None
    is_af = rl.upper() == "AFIB/AFL"
    return (0 if is_af and c == 1 else c), c, is_af


def build_case(case, subj):
    import vitaldb
    rows = read_ann(case)
    t, code, raw, af, badq, other = [], [], [], [], [], Counter()
    for r in rows:
        bt = (r.get("beat_type") or "").strip()
        rl = (r.get("rhythm_label") or "").strip()
        if not bt or rl.lower() == "noise":
            continue
        m = map_beat(bt, rl)
        if m is None:
            other[bt] += 1
            continue
        c, c_raw, is_af = m
        raw.append(c_raw)
        t.append(float(r["time_second"])); code.append(c)
        af.append(is_af)
        badq.append(str(r.get("bad_signal_quality", "")).strip().lower() in ("1", "true", "yes"))
    vf = vitaldb.VitalFile(str(ROOT_V / "vital_files" / f"{case:04d}.vital"), [TRACK])
    if TRACK not in vf.get_track_names():
        return None, {"case": case, "reason": "no ECG_II track"}, other
    x = vf.to_numpy([TRACK], 1 / FS)[:, 0].astype(np.float32)
    # amendment A-L4TIME (corrected): time_second counts from the start of the whole .vital file. A
    # track-filtered VitalFile sets dtstart to the first ECG_II record, so to_numpy counts from there.
    file_start = vitaldb.VitalFile(str(ROOT_V / "vital_files" / f"{case:04d}.vital"), header_only=True).dtstart
    t0_ecg = vf.dtstart - file_start
    t = np.asarray(t) - t0_ecg
    if len(t) == 0:
        return None, {"case": case, "reason": "no non-noise beats"}, other
    w0 = max(0.0, t.min() - MARGIN)
    w1 = min(len(x) / FS, t.max() + MARGIN)
    seg = x[int(w0 * FS):int(np.ceil(w1 * FS))]
    seg, nan = fill_nan(seg, FS)
    s = np.round((t - w0) * FS).astype(np.int64)
    inside = (s >= 0) & (s < len(seg))
    nanfrac = np.array([nan[max(0, i - FS):i + FS].mean() if ok else 1.0 for i, ok in zip(s, inside)])
    keep = inside & (nanfrac <= 0.10)
    np.savez_compressed(CACHE / f"{case}.npz", sig=seg, fs=FS, samples=s[keep], y=np.asarray(code)[keep],
                        af=np.asarray(af)[keep], y_raw=np.asarray(raw)[keep], badq=np.asarray(badq)[keep], subject=subj, case=case, w0=w0)
    info = {"case": case, "subject": subj, "minutes": round(len(seg) / FS / 60, 1), "beats": int(keep.sum()),
            "excluded_nan_or_outside": int((~keep).sum()), "nan_fraction": round(float(nan.mean()), 4),
            "ecg_track_offset_s": round(float(t0_ecg), 3)}
    return (np.asarray(code)[keep], np.asarray(af)[keep], np.asarray(badq)[keep]), info, other


def manifest():
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(ROOT_V / "clinical_data.csv", newline="", encoding="utf-8-sig") as f:
        subj_of = {int(r["caseid"]): int(r["subjectid"]) for r in csv.DictReader(f)}
    sv = sums((ROOT_V / "SHA256SUMS.txt").read_text())
    cls_beats, cls_subj, af_beats_subj, other_codes = np.zeros(5, int), {}, Counter(), Counter()
    infos, excluded, af_total, badq_total, columns = [], [], 0, 0, None
    for case in cases():
        if columns is None:
            columns = list(read_ann(case)[0].keys())
        subj = subj_of.get(case, -case)
        lab, info, other = build_case(case, subj)
        other_codes.update(other)
        if lab is None:
            excluded.append(info)
            continue
        y, af, bq = lab
        infos.append(info)
        cls_beats += np.bincount(y, minlength=5)
        for c in np.unique(y):
            cls_subj.setdefault(int(c), set()).add(subj)
        af_beats_subj[subj] += int(af.sum()); af_total += int(af.sum()); badq_total += int(bq.sum())
    subjects = {i["subject"] for i in infos}
    out = {
        "benchmark": "L4 VitalDB Arrhythmia 1.0.0 + VitalDB 1.0.0 SNUADC/ECG_II (500 Hz)",
        "label_mapping": "amendment A-L4MAP: AF = AFIB/AFL; S inside AFIB/AFL -> N (AAMI); y_raw keeps published codes",
        "columns": columns, "code_map": CODE, "unmapped_codes": dict(other_codes),
        "cases_included": len(infos), "subjects": len(subjects), "cases_excluded": excluded,
        "class_beats": dict(zip(CLASSES, cls_beats.tolist())),
        "class_subjects": {CLASSES[c]: len(s) for c, s in sorted(cls_subj.items())},
        "af_beats": af_total, "af_subjects_ge100": sum(v >= 100 for v in af_beats_subj.values()),
        "bad_quality_beats": badq_total,
        "beats_excluded_nan_or_outside": sum(i["excluded_nan_or_outside"] for i in infos),
        "window_minutes": {"min": min(i["minutes"] for i in infos), "median": float(np.median([i["minutes"] for i in infos])),
                           "max": max(i["minutes"] for i in infos)},
        "cases": {i["case"]: {"subject": i["subject"], "minutes": i["minutes"], "nan_fraction": i["nan_fraction"]} for i in infos},
        "sha256_vital": {i["case"]: sv[f"vital_files/{i['case']:04d}.vital"] for i in infos},
        "sha256_annotations": sums((ROOT_A / "SHA256SUMS.txt").read_text()),
    }
    S, V = out["class_beats"]["S"], out["class_beats"]["V"]
    out["eligibility"] = {
        "S": S >= 1000 and out["class_subjects"].get("S", 0) >= 20,
        "V": V >= 1000 and out["class_subjects"].get("V", 0) >= 20,
        "AF": out["af_subjects_ge100"] >= 20}
    Path("benchmarks").mkdir(exist_ok=True)
    Path("benchmarks/r4_manifest.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("columns", "unmapped_codes", "cases_included", "subjects", "class_beats",
                                          "class_subjects", "af_beats", "af_subjects_ge100", "bad_quality_beats",
                                          "beats_excluded_nan_or_outside", "window_minutes", "eligibility")}, indent=1))
    print("excluded cases:", len(excluded))


def check():
    """A-L4TIME validity check (label-free): pooled detector Se / +P against the cached reference beat times."""
    from rhythmcheck import data, dsp, metrics
    n_ref = n_det = n_hit = 0
    worst = []
    for p in sorted(CACHE.glob("*.npz")):
        z = np.load(p)
        sig = dsp.preprocess(z["sig"].astype(np.float32), FS)
        ref = np.round(z["samples"] * data.FS / FS).astype(int)
        det = dsp.detect_beats(sig)
        ri, _ = metrics.match_peaks(ref, det, int(0.15 * data.FS)) if len(det) and len(ref) else ([], [])
        n_ref += len(ref); n_det += len(det); n_hit += len(ri)
        worst.append((len(ri) / max(1, len(ref)), int(z["case"])))
    se, ppv = n_hit / n_ref, n_hit / max(1, n_det)
    out = {"detector_se": se, "detector_ppv": ppv, "valid": se >= 0.99, "cases_se_lt_0.9": sum(s < 0.9 for s, _ in worst)}
    Path("benchmarks/r4_timebase_check.json").write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    {"download": download, "manifest": manifest, "check": check}[sys.argv[1]]()
