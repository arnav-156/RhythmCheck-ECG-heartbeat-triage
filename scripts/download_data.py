"""Download MIT-BIH Arrhythmia DB (48 records, ~100 MB) and the noise records of the
MIT-BIH Noise Stress Test DB (bw, ma, em) from PhysioNet. Resumable, retries on timeouts.

Usage: python scripts/download_data.py [--out data]
"""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.request
from pathlib import Path

BASE = "https://physionet.org/files/{db}/1.0.0/{name}"
MITDB = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 111, 112, 113, 114, 115, 116, 117,
         118, 119, 121, 122, 123, 124, 200, 201, 202, 203, 205, 207, 208, 209, 210, 212, 213,
         214, 215, 217, 219, 220, 221, 222, 223, 228, 230, 231, 232, 233, 234]
NSTDB = ["bw", "ma", "em"]
EXTRA = {"svdb": ("hea", "dat", "atr"), "incartdb": ("hea", "dat", "atr"),
         "afdb": ("hea", "atr", "qrs"),  # afdb: rhythm labels + beat times only, no signals needed
         # Round 3 locked benchmarks (project_memory/BENCHMARK_REGISTRY.md): never used for development
         "edb": ("hea", "dat", "atr"), "ltafdb": ("hea", "dat", "atr"),
         # Round 4 development: long-recording stratum (project_memory/ROUND4_PROTOCOL.md)
         "ltdb": ("hea", "dat", "atr")}


def fetch(db: str, name: str, dest: Path, retries: int = 6) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(BASE.format(db=db, name=name), timeout=120) as r:
                data = r.read()
            tmp = dest.with_suffix(dest.suffix + ".part")  # atomic: no half files
            tmp.write_bytes(data)
            tmp.replace(dest)
            return
        except Exception as e:  # network flakiness: back off and retry
            print(f"  {db}/{name} attempt {attempt} failed: {e}")
            time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"could not download {db}/{name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--external", action="store_true",
                    help="also fetch the MIT-BIH Supraventricular Arrhythmia DB (development pool, ~55 MB)")
    ap.add_argument("--extra", nargs="*", default=[], choices=sorted(EXTRA),
                    help="extra databases: incartdb (round-2 benchmark, ~800 MB), afdb (RR/rhythm only, ~10 MB), "
                         "edb (~465 MB) and ltafdb (~3.4 GB): round-3 locked benchmarks")
    args = ap.parse_args()
    jobs = []
    for db in (["svdb"] if args.external else []) + args.extra:
        names = urllib.request.urlopen(BASE.format(db=db, name="RECORDS"), timeout=120).read().decode().split()
        out = Path(args.out) / db
        out.mkdir(parents=True, exist_ok=True)
        jobs += [(db, f"{rec}.{ext}", out / f"{rec}.{ext}") for rec in names for ext in EXTRA[db]]
    for db, records, exts in [("mitdb", [str(r) for r in MITDB], ("hea", "dat", "atr")),
                              ("nstdb", NSTDB, ("hea", "dat"))]:
        out = Path(args.out) / db
        out.mkdir(parents=True, exist_ok=True)
        jobs += [(db, f"{rec}.{ext}", out / f"{rec}.{ext}") for rec in records for ext in exts]
    def safe(j):
        try:
            fetch(*j)
        except RuntimeError as e:  # e.g. an afdb record without a .qrs file
            print(e)
    with ThreadPoolExecutor(8) as ex:  # PhysioNet is slow per connection; parallelise
        list(ex.map(safe, jobs))
    print(f"done: {len(jobs)} files in {args.out}/")


if __name__ == "__main__":
    main()
