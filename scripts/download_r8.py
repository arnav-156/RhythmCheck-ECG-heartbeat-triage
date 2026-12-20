"""Round-8 downloads (research/DATASET_RESERVATION_R8.md). Files are stored and checksummed; no label is parsed.
Usage: python -m scripts.download_r8 butqdb|ltstdb|cinc2017|cinc2011
"""
import hashlib
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

S3, PN = "https://physionet-open.s3.amazonaws.com/", "https://physionet.org/files/"
BLOCK_H = 1  # amendment A-L8; records fetched before it hold 4 h and are cut here
PART = 2_000_000


def get(url, a=None, b=None):
    """Whole file, or bytes a..b inclusive, with retries. Length is always checked."""
    for k in range(40):
        try:
            h = {"Range": f"bytes={a}-{b}"} if a is not None else {}
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
                d = r.read()
                n = int(r.headers["Content-Length"])
            if len(d) == n and (a is None or n == b - a + 1):
                return d
        except Exception:  # dropped connection or rate limit
            pass
        time.sleep(min(30, 2 + k))
    raise RuntimeError(f"failed {url} {a}-{b}")


def ranged(pool, url, a, b, part=PART):
    return b"".join(pool.map(lambda i: get(url, i, min(i + part - 1, b)), range(a, b + 1, part)))


def store(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    t = p.with_name(p.name + ".part"); t.write_bytes(d); t.replace(p)


def sums(base):
    return {l.split(maxsplit=1)[1].strip(): l.split()[0] for l in get(base + "SHA256SUMS.txt").decode().splitlines() if l.strip()}


def whole(base, names, out, workers=12):
    """Files verified against the publisher's SHA-256 list."""
    ref = sums(base)
    with ThreadPoolExecutor(workers) as pool:
        for n in names(ref):
            p = out / n
            if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == ref[n]:
                continue
            size = int(urllib.request.urlopen(urllib.request.Request(base + n, method="HEAD"), timeout=60).headers["Content-Length"])
            d = ranged(pool, base + n, 0, size - 1)
            assert hashlib.sha256(d).hexdigest() == ref[n], n
            store(p, d); print(n, size, flush=True)


def butqdb():
    whole(S3 + "butqdb/1.0.0/", lambda r: sorted(n for n in r if "_ECG." in n or "_ANN." in n or n == "subject-info.csv"), Path("data/butqdb"))


def archive(base, names, out):
    """No SHA-256 list is published for these: the zip/gzip CRC is the integrity check."""
    with ThreadPoolExecutor(12) as pool:
        for n in names:
            if not (out / n).exists():
                size = int(urllib.request.urlopen(urllib.request.Request(base + n, method="HEAD"), timeout=60).headers["Content-Length"])
                store(out / n, ranged(pool, base + n, 0, size - 1)); print(n, size, flush=True)


def cinc2017():
    archive(S3 + "challenge-2017/1.0.0/", ["training2017.zip", "REFERENCE-v3.csv"], Path("data/cinc2017"))


def cinc2011():
    archive(S3 + "challenge-2011/1.0.0/", ["set-a.tar.gz"], Path("data/cinc2011"))


def ltst_layout(hea):
    """(signals, fs, frames) from a header's first line."""
    f = hea.splitlines()[0].split()
    return int(f[1]), float(f[2].split("/")[0]), int(f[3])


def ltstdb():
    base, out = PN + "ltstdb/1.0.0/", Path("data/ltstdb")
    ref = sums(base)
    seen = {}
    for r in get(base + "RECORDS").decode().split():
        seen.setdefault(r[2:5], r)  # s20011: 2 signals, subject 001, record 1
    with ThreadPoolExecutor(16) as pool:
        def small(n):
            p = out / n
            if not p.exists():
                d = get(base + n); assert hashlib.sha256(d).hexdigest() == ref[n], n
                store(p, d)
        list(pool.map(small, [f"{r}.{e}" for r in seen.values() for e in ("hea", "atr")]))
        for r in seen.values():
            t = (out / f"{r}.hea").read_text(errors="replace")
            if "European" in t:  # shares data with edb (consumed): not used
                print(r, "excluded: header declares overlap with edb", flush=True); continue
            ns, fs, n = ltst_layout(t)
            m = int(BLOCK_H * 3600 * fs)
            for nm, f0 in (("first", 0), ("last", (n - m) // 2 * 2)):
                p, old = out / f"{r}_{nm}1h.dat", out / f"{r}_{nm}.dat"
                if p.exists():
                    continue
                k = m * ns * 3 // 2
                if old.exists():
                    f4 = 0 if nm == "first" else (n - 4 * m) // 2 * 2
                    i = (f0 - f4) * ns * 3 // 2
                    store(p, old.read_bytes()[i:i + k]); assert p.stat().st_size == k; continue
                a = f0 * ns * 3 // 2  # format 212: 1.5 bytes per sample, f0 is even
                store(p, ranged(pool, base + f"{r}.dat", a, a + m * ns * 3 // 2 - 1, 500_000))
            print(r, ns, "signals", n, "frames", flush=True)


if __name__ == "__main__":
    globals()[sys.argv[1]]()
