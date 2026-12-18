"""Round-4 P1 (pipeline): per-beat signal-quality routing. Development data only.

Threshold rule fixed before looking at NH: thr = 99th percentile of per-beat noise (dsp.beat_noise)
over app-detector beats of the 100 CORE records (clean clinical recordings), i.e. <= 1 % of CORE beats
are re-routed. Beats above thr are reported as Q ("unreadable: signal quality") and flagged for review.
Scored on NH by expert quality class (end-to-end, B4 predictions from E0) and on CORE (detector beats).

Usage: python -m scripts.p1_sqi_r4
"""
import json
import re
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data, dsp
from scripts.devext_r4 import NH_ROOT, load


def core_noise():
    vals = []
    for root, recs in ((Path("data/mitdb"), [str(r) for r in data.DS1]), (Path("data/svdb"), sorted(p.stem for p in Path("data/svdb").glob("*.hea")))):
        for rec in recs:
            raw, fs, *_ = data.load_annotated(root / rec)
            s = dsp.preprocess(raw, fs)
            vals.append(dsp.beat_noise(s, dsp.detect_beats(s)))
    return np.concatenate(vals)


def nh_noise():
    """Per detected beat, in the cache's det order (subjects sorted, strips in build order)."""
    by = {}
    for h in sorted(NH_ROOT.glob("*.hea")):
        by.setdefault(h.stem.split("-")[0], []).append(h.stem)
    out, strip_q = [], {}
    for subj in sorted(by):
        for st in by[subj]:
            r = wfdb.rdrecord(str(NH_ROOT / st))
            s = dsp.preprocess(r.p_signal[:, 0].astype(np.float32), r.fs)
            out.append(dsp.beat_noise(s, dsp.detect_beats(s)))
            strip_q[int(st.replace("-", ""))] = re.search(r"CLASS:(\w+)", " ".join(r.comments)).group(1)
    return np.concatenate(out), strip_q


def auc(score, lab):
    o = np.argsort(score); rk = np.empty(len(o)); rk[o] = np.arange(1, len(o) + 1)
    n1 = lab.sum(); n0 = len(lab) - n1
    return float((rk[lab].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main():
    cn = core_noise()
    thr = float(np.percentile(cn, 99))
    d = load("nh")
    z = np.load("results/oof_r4/e0_B4_nh.npz")
    pr_det = z["pr_det"]
    nz, strip_q = nh_noise()
    assert len(nz) == len(pr_det), (len(nz), len(pr_det))
    y = d["sym"].astype(int)
    ri, di = d["match_ref"], d["match_det"]
    det_y = np.full(len(pr_det), -1); det_y[di] = y[ri]
    q = np.array([strip_q[s] for s in d["det_strip"]])
    out = {"threshold_core_p99": thr, "core_beats": int(len(cn)),
           "auc_beat_noise_N2_vs_clean": auc(nz[np.isin(q, ["N2", "Clean"])], q[np.isin(q, ["N2", "Clean"])] == "N2"),
           "auc_beat_noise_N1N2_vs_clean": auc(nz, q != "Clean")}
    route = nz > thr
    for qc in ("Clean", "N1", "N2"):
        m = q == qc
        extra = m & (det_y < 0)
        rv = m & (det_y == 2)
        newp = np.where(route, 4, pr_det)
        row = {"detections": int(m.sum()), "routed": float(route[m].mean())}
        for tag, p in (("B4", pr_det), ("P1", newp)):
            called_v = m & (p == 2)
            tp = int((rv & (p == 2)).sum())
            row[tag] = {"V_se": tp / max(1, int(rv.sum())), "V_ppv": tp / max(1, int(called_v.sum())),
                        "false_V_from_extra": int((extra & (p == 2)).sum()), "S_calls": int((m & (p == 1)).sum()),
                        "flagged": float((m & (p != 0)).mean())}
        out[qc] = row
    Path("results/p1_sqi_r4.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
