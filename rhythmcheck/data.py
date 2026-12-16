"""MIT-BIH record lists, AAMI class mapping and record loading."""
from pathlib import Path

import numpy as np
import wfdb

# Inter-patient split of de Chazal et al. 2004. Paced records 102, 104, 107, 217 are excluded.
DS1 = [101, 106, 108, 109, 112, 114, 115, 116, 118, 119, 122, 124, 201, 203, 205, 207, 208, 209,
       215, 220, 223, 230]
DS2 = [100, 103, 105, 111, 113, 117, 121, 123, 200, 202, 210, 212, 213, 214, 219, 221, 222, 228,
       231, 232, 233, 234]
PACED = [102, 104, 107, 217]

CLASSES = ["N", "S", "V", "F", "Q"]
CLASS_NAMES = {"N": "Normal", "S": "Supraventricular ectopic", "V": "Ventricular ectopic",
               "F": "Fusion", "Q": "Other / unclassifiable"}
# ANSI/AAMI EC57 mapping of MIT-BIH beat annotation symbols.
AAMI = {**{s: 0 for s in "NLRej"}, **{s: 1 for s in "AaJS"}, **{s: 2 for s in "VE"},
        "F": 3, **{s: 4 for s in "/fQ"}}
FS = 360  # MIT-BIH sampling rate; every signal is resampled to this rate.


def load_record(rec, root="data/mitdb"):
    """Return (MLII signal in mV, fs, beat sample indices, AAMI labels) for one record."""
    path = str(Path(root) / str(rec))
    r = wfdb.rdrecord(path)
    ch = r.sig_name.index("MLII")
    sig = r.p_signal[:, ch].astype(np.float32)
    ann = wfdb.rdann(path, "atr")
    keep = [i for i, s in enumerate(ann.symbol) if s in AAMI]
    samples = np.asarray(ann.sample)[keep]
    labels = np.array([AAMI[ann.symbol[i]] for i in keep], dtype=np.int64)
    return sig, r.fs, samples, labels


def load_annotated(path, leads=("MLII", "II")):
    """Any WFDB record with beat annotations -> (signal, fs, lead, samples, AAMI labels, rhythm).

    Lead: first of `leads` present, else channel 0. rhythm[i] is the rhythm annotation in force at
    beat i ('' if the record has none); used only for training targets and stratified analysis.
    """
    r = wfdb.rdrecord(str(path))
    ch = next((r.sig_name.index(l) for l in leads if l in r.sig_name), 0)
    ann = wfdb.rdann(str(path), "atr")
    keep, rhythm, cur = [], [], ""
    for i, (s, note) in enumerate(zip(ann.symbol, ann.aux_note)):
        if s == "+" and note:
            cur = note.strip("\x00 ").lstrip("(")
        elif s in AAMI:
            keep.append(i); rhythm.append(cur)
    samples = np.asarray(ann.sample)[keep]
    labels = np.array([AAMI[ann.symbol[i]] for i in keep], dtype=np.int64)
    return r.p_signal[:, ch].astype(np.float32), r.fs, r.sig_name[ch], samples, labels, np.array(rhythm)
