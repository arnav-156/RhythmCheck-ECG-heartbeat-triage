"""Stretch goal: robustness to real noise from the MIT-BIH Noise Stress Test DB.

Baseline wander ('bw') and muscle artefact ('ma') recordings are scaled to a target SNR and added
to the first 10 minutes of each DS2 record (raw signal, before our filtering). The full pipeline
(detector + features + classifier) runs on the noisy signal; detected beats are matched to the
reference annotations (150 ms). SNR definition: 10*log10(var(clean) / var(noise)) on the raw signal.
"""
import json
from pathlib import Path

import numpy as np
import wfdb

from rhythmcheck import data, dsp, features, metrics
from rhythmcheck.pipeline import Predictor

SNRS = [None, 24, 12, 6, 0]
MINUTES = 10


def main():
    pred = Predictor.load("models")
    noise = {n: wfdb.rdrecord(f"data/nstdb/{n}").p_signal[:, 0] for n in ["bw", "ma"]}
    n_samp = MINUTES * 60 * data.FS
    out = {}
    for kind in ["bw", "ma"]:
        for snr in SNRS:
            if snr is None and kind == "ma":
                continue
            key = "clean" if snr is None else f"{kind}_{snr}dB"
            ys, ps, R, D, Mt, A = [], [], 0, 0, 0, 0
            for i, rec in enumerate(data.DS2):
                raw, fs, s, lab = data.load_record(rec)
                raw = raw[:n_samp]; keep = s < n_samp; s, lab = s[keep], lab[keep]
                if snr is not None:
                    nz = noise[kind]
                    off = (i * 37 * data.FS) % (len(nz) - n_samp)  # different noise excerpt per record
                    nz = nz[off: off + n_samp] - nz[off: off + n_samp].mean()
                    raw = raw + nz * np.sqrt(raw.var() / nz.var() / 10 ** (snr / 10))
                sig = dsp.preprocess(raw, fs)
                det = dsp.detect_beats(sig)
                ri, di = metrics.match_peaks(s, det, int(0.15 * data.FS))
                w, f = features.extract(sig, det)
                ps.append(pred.predict_proba(w[di], f[di])); ys.append(lab[ri])
                R += len(s); D += len(det); Mt += len(ri); A += int(np.isin(lab, [1, 2, 3]).sum())
            y, p = np.concatenate(ys), np.concatenate(ps)
            r = metrics.per_class(y, p.argmax(1))
            flag = (p.argmax(1) != 0) | (p.max(1) < pred.tau)
            abn = np.isin(y, [1, 2, 3])
            out[key] = {"det_se": Mt / R, "det_ppv": Mt / max(D, 1), "S_se": r["S"]["se"],
                        "S_ppv": r["S"]["ppv"], "V_se": r["V"]["se"], "V_ppv": r["V"]["ppv"],
                        "macro_f1_NSV": r["macro_f1_NSV"],
                        # missed detections count as "not captured"
                        "review_capture_abnormal": float(flag[abn].sum() / max(1, A)),
                        "review_fraction": float(flag.mean())}
            print(key, {k: round(v, 3) for k, v in out[key].items()}, flush=True)
    Path("results/noise_eval.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
