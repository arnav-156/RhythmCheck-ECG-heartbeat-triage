"""Download MIT-BIH Arrhythmia DB (48 records, ~100 MB) and the noise records of the
MIT-BIH Noise Stress Test DB (bw, ma, em) from PhysioNet. Resumable, retries on timeouts.

Usage: python scripts/download_data.py [--out data]
"""
import argparse
import time
import urllib.request
from pathlib import Path

BASE = "https://physionet.org/files/{db}/1.0.0/{name}"
MITDB = [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 111, 112, 113, 114, 115, 116, 117,
         118, 119, 121, 122, 123, 124, 200, 201, 202, 203, 205, 207, 208, 209, 210, 212, 213,
         214, 215, 217, 219, 220, 221, 222, 223, 228, 230, 231, 232, 233, 234]
NSTDB = ["bw", "ma", "em"]


def fetch(db: str, name: str, dest: Path, retries: int = 6) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(BASE.format(db=db, name=name), timeout=120) as r:
                data = r.read()
            dest.write_bytes(data)
            return
        except Exception as e:  # network flakiness: back off and retry
            print(f"  {db}/{name} attempt {attempt} failed: {e}")
            time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"could not download {db}/{name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    for db, records, exts in [("mitdb", [str(r) for r in MITDB], ("hea", "dat", "atr")),
                              ("nstdb", NSTDB, ("hea", "dat"))]:
        out = Path(args.out) / db
        out.mkdir(parents=True, exist_ok=True)
        for rec in records:
            for ext in exts:
                fetch(db, f"{rec}.{ext}", out / f"{rec}.{ext}")
            print(f"{db}/{rec} ok")


if __name__ == "__main__":
    main()
