"""Track A event audit: one final state and one reason for every reference beat and every detection, for S2, A7_flag
and D7_gate (seed 0). Development data. Full tables: data/cache/r7/states_<db>.npz; counts: results/r7/event_states.json
Usage: python -m scripts.event_states_r7"""
import json

import numpy as np

from rhythmcheck.data import CLASSES
from rhythmcheck.pipeline import Predictor
from scripts.audit_r7 import C7, RES
from scripts.devext_r4 import load
from scripts.experiments_r7 import s2_events, validity


def states(pr, flag, removed, uncertain):
    """Final state per detection; every detection gets exactly one."""
    s = np.array([f"passed -> {c}" for c in CLASSES])[pr].astype("U40")
    s = np.where(flag & (pr == 0), "passed -> N, flagged (confidence < tau)", s)
    s = np.where(uncertain, "flagged uncertain (V call -> Q)", s)
    return np.where(removed, "rejected by filter", s)


def main():
    pred, val = Predictor.load("models"), json.loads((RES / "validator.json").read_text())
    out = {"note": "seed-0 validator; D7 final classes of kept events are S2's here (re-extraction changes are in D7_gate.json)"}
    for db in ("nh", "long"):
        d = load(db)
        lab, ref, un, st, pr, fl, conf = s2_events(db, d, pred)
        v, no = validity(db, d)[0], np.zeros(len(pr), bool)
        kind = np.where(lab < 0, "extra detection", np.char.add("matched ", np.array([*CLASSES])[np.maximum(lab, 0)]))
        S = {"S2": states(pr, fl, no, no), "A7_flag": states(pr, fl, no, (pr == 2) & (v < val["theta_A"])), "D7_gate": states(pr, fl, v < val["theta_D"], no)}
        y, hit = d["sym"].astype(int), np.zeros(len(d["sym"]), bool)
        hit[d["match_ref"]] = True
        o = {"reference": {c: {"reference": int((y == i).sum()), "detected": int(((y == i) & hit).sum()), "missed": int(((y == i) & ~hit).sum())} for i, c in enumerate(CLASSES)}, "detections": len(pr)}
        for n, s in S.items():
            o[n] = {k: {t: int(c) for t, c in zip(*np.unique(s[kind == k], return_counts=True))} for k in np.unique(kind)}
            assert sum(sum(x.values()) for x in o[n].values()) == len(pr), "an event has no state"
        assert sum(r["detected"] for r in o["reference"].values()) == int((lab >= 0).sum())
        out[db] = o
        np.savez_compressed(C7 / f"states_{db}.npz", unit=un, strip=st, sample=d["det_s"], ref_index=ref, label=lab, validity=v, s2_class=pr, s2_conf=conf, **S)
        print(db, json.dumps(o["reference"]))
        for n in S:
            print(" ", n, {k: o[n][k] for k in ("matched V", "extra detection", "matched N")})
    (RES / "event_states.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
