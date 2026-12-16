"""E-det: detector variants evaluated on DS1 only (selection), DS2 reported once for the winner."""
import sys
import time
import numpy as np
import scipy.signal as ss
from rhythmcheck import data, dsp, metrics

def det(sig, power=2, frac=0.3, band=(5, 15)):
    sos = ss.butter(2, band, btype="bandpass", fs=360, output="sos")
    x = ss.sosfiltfilt(sos, sig)
    e = np.abs(np.gradient(x)) ** power
    win = int(0.15 * 360)
    e = np.convolve(e, np.ones(win) / win, mode="same")
    blk = 720
    hi = np.array([np.percentile(e[i:i + blk], 98) for i in range(0, len(e), blk)])
    hi = ss.medfilt(np.repeat(hi, blk)[:len(e)], 5)
    thr = frac * np.maximum(hi, 0.05 * np.median(hi[hi > 0]))
    p, _ = ss.find_peaks(e, height=thr, distance=90)
    rr = np.diff(p); extra = []
    for k, d in enumerate(rr):
        med = np.median(rr[max(0, k - 8):k + 1])
        if d > 1.66 * med:
            a, b = p[k] + 90, p[k + 1] - 90
            if b > a:
                p2, _ = ss.find_peaks(e[a:b], height=0.5 * thr[a:b], distance=90); extra.extend(a + p2)
    p = np.sort(np.concatenate([p, np.asarray(extra, int)]))
    return np.unique(dsp.refine_peaks(sig, p))

def xqrs(sig):
    import wfdb.processing as wp
    x = wp.XQRS(sig=sig.astype(float), fs=360); x.detect(verbose=False)
    return dsp.refine_peaks(sig, np.asarray(x.qrs_inds))

variants = {"current_sq_0.3": dict(power=2, frac=0.3), "sq_0.15": dict(power=2, frac=0.15),
            "abs_0.3": dict(power=1, frac=0.3), "abs_0.4": dict(power=1, frac=0.4),
            "abs_0.3_band5-20": dict(power=1, frac=0.3, band=(5, 20)),
            "abs_0.3_band3-20": dict(power=1, frac=0.3, band=(3, 20))}
recs = data.DS2 if "ds2" in sys.argv else data.DS1
cache = {r: data.load_record(r) for r in recs}
names = [] if "tw" in sys.argv else ([a for a in sys.argv[1:] if a != "ds2"] or list(variants) + ["xqrs"])
for name in names:
    t0 = time.time(); R = D = M = 0; worst = []
    for r, (raw, fs, s, l) in cache.items():
        sig = dsp.preprocess(raw, fs)
        d = xqrs(sig) if name == "xqrs" else det(sig, **variants[name])
        ri, _ = metrics.match_peaks(s, d, 54)
        R += len(s); D += len(d); M += len(ri); worst.append((len(ri) / len(s), r))
    print(f"{name:20s} Se {M/R:.4f} +P {M/D:.4f}  worst Se {sorted(worst)[:3]}  {time.time()-t0:.0f}s", flush=True)

def det_tw(sig, frac=0.3, band=(5, 20), tw=0.5):
    sos = ss.butter(2, band, btype="bandpass", fs=360, output="sos")
    x = ss.sosfiltfilt(sos, sig)
    e = np.convolve(np.abs(np.gradient(x)), np.ones(54) / 54, mode="same")
    p = det(sig, power=1, frac=frac, band=band)
    keep = []
    for i in p:  # T-wave / duplicate rejection (Pan-Tompkins): close & much weaker than previous
        if keep and i - keep[-1] < 72:
            if e[i] > e[keep[-1]]: keep[-1] = i
            continue
        if keep and i - keep[-1] < 130 and e[i] < tw * e[keep[-1]]:
            continue
        keep.append(i)
    return np.asarray(keep, int)

for fr, tw in [(0.3, 0.5), (0.3, 0.4), (0.35, 0.5)]:
    variants[f"tw_{fr}_{tw}"] = ("tw", fr, tw)
if __name__ == "__main__" and "tw" in sys.argv:
    for name in [k for k in variants if k.startswith("tw_")]:
        _, fr, tw = variants[name]; R = D = M = 0; worst = []
        for r, (raw, fs, s, l) in cache.items():
            sig = dsp.preprocess(raw, fs); d = det_tw(sig, fr, (5, 20), tw)
            ri, _ = metrics.match_peaks(s, d, 54); R += len(s); D += len(d); M += len(ri)
            worst.append((round(len(ri) / len(s), 4), round(len(ri) / max(1, len(d)), 4), r))
        print(f"{name:14s} Se {M/R:.4f} +P {M/D:.4f} worst-ppv {sorted(worst, key=lambda w: w[1])[:3]}", flush=True)
