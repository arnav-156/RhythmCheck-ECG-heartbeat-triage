"""Round-7 benchmark downloads (no label is parsed here; files are only stored and checksummed).

iridia : IRIDIA-AF is one 10.5 GB zip on Zenodo. Members are fetched by HTTP range using the zip's central
         directory (data/iridia_af/zip_index.json) and verified against the directory's CRC-32.
         Subset rule, from metadata.csv only: one record per patient (the patient's lowest record id), patients in
         random order (numpy default_rng(7)), first N_PAT patients, first 24-h file (_00) of the record.
nsrdb  : MIT-BIH Normal Sinus Rhythm DB from the PhysioNet S3 mirror, verified against SHA256SUMS.txt.
Usage: python -m scripts.download_r7 iridia|nsrdb
"""
import hashlib
import json
import re
import struct
import sys
import time
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("data/iridia_af")
URL = "https://zenodo.org/api/records/8405941/files/iridia-af-records-v1.0.1.zip/content"
S3 = "https://physionet-open.s3.amazonaws.com/nsrdb/1.0.0/"
N_PAT, SEED = 60, 7


def selection():
    m = pd.read_csv(ROOT / "metadata.csv").sort_values("record_id").groupby("patient_id").first().reset_index()
    order = np.random.default_rng(SEED).permutation(len(m))
    return m.iloc[order[:N_PAT]]["record_id"].tolist()


def ranged(url, a, b=None, buf=b""):
    """Bytes a..b inclusive (b None: to the end), resumed after dropped connections."""
    end = b
    for _ in range(60):
        try:
            rq = urllib.request.Request(url, headers={"Range": f"bytes={a + len(buf)}-{'' if b is None else b}"})
            with urllib.request.urlopen(rq, timeout=60) as r:
                assert r.status == 206
                if end is None:
                    end = int(r.headers["Content-Range"].split("/")[1]) - 1
                while chunk := r.read(1 << 16):
                    buf += chunk
        except Exception:  # dropped connection or rate limit: wait, then resume at the byte reached
            time.sleep(3)
        if end is not None and len(buf) == end - a + 1:
            return buf
    raise RuntimeError(f"incomplete {url} {a}-{b}")


def save(out, d):
    tmp = out.with_suffix(out.suffix + ".part")
    tmp.write_bytes(d)
    tmp.replace(out)


def fetch_member(e):
    out = ROOT / "records" / e["name"].split("/")[-1]
    if out.exists() and out.stat().st_size == e["size"]:
        return out.name, "kept"
    b = ranged(URL, e["off"], e["off"] + 30 + len(e["name"]) + 300 + e["csize"])  # 300: extra-field upper bound
    n, x = struct.unpack("<HH", b[26:30])
    body = b[30 + n + x: 30 + n + x + e["csize"]]
    d = zlib.decompress(body, -15) if e["comp"] == 8 else body
    assert len(d) == e["size"] and zlib.crc32(d) == e["crc"], e["name"]
    save(out, d)
    return out.name, "ok"


def fetch_s3(item):
    sha, name = item
    out = Path("data/nsrdb") / name
    if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() == sha:
        return name, "kept"
    d = ranged(S3 + name, 0)
    assert hashlib.sha256(d).hexdigest() == sha, name
    save(out, d)
    return name, "ok"


def main(which):
    if which == "iridia":
        (ROOT / "records").mkdir(exist_ok=True)
        want = {f"{r}_{s}" for r in selection() for s in ("ecg_labels.csv", "ecg_00.h5")}
        todo = [e for e in json.loads((ROOT / "zip_index.json").read_text()) if e["name"].split("/")[-1] in want]
        assert len(todo) == 2 * N_PAT, len(todo)
        todo.sort(key=lambda e: e["csize"])
        print("GB", sum(e["csize"] for e in todo) / 1e9, flush=True)
        fn, workers = fetch_member, 8
    else:
        lines = [ln.split() for ln in Path("data/nsrdb/SHA256SUMS.txt").read_text().splitlines() if ln.strip()]
        todo = [(s, n) for s, n in lines if re.fullmatch(r"\d+\.(hea|dat|atr)", n)]
        fn, workers = fetch_s3, 4
    with ThreadPoolExecutor(workers) as ex:
        for i, (n, s) in enumerate(ex.map(fn, todo)):
            print(i + 1, "/", len(todo), n, s, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
