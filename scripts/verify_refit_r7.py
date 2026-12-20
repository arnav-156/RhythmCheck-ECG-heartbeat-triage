"""Refit S2's LightGBM from the training cache and compare it with the deployed file (round-7 reproducibility check).
Usage: python -m scripts.verify_refit_r7"""
import hashlib
import json
import platform
import tempfile
from pathlib import Path

import lightgbm
import numpy as np

from rhythmcheck import model as M
from rhythmcheck.pipeline import Predictor, save_booster
from scripts import experiments_r4 as R4, experiments_r5 as R5

W, X, y, rec, _ = R4.build("ref")
Xa = np.column_stack([X, R5._pdev_block(W, X, rec)])
del W
cols = R4.cols(R5.BASE) + R4.BLOCKS["ATR"] + [X.shape[1], X.shape[1] + 1]
m = M.fit_lgbm(Xa[:, cols], y, 1.0, seed=0)
d = np.abs(M.proba(m, Xa[:, cols]) - M.proba(Predictor.load("models").lgbm, Xa[:, cols]))
p = Path(tempfile.mkdtemp()) / "lgbm.txt"
save_booster(m.booster_, p)
h = lambda q: hashlib.sha256(q.read_bytes().replace(b"\r", b"")).hexdigest()
out = {"python": platform.python_version(), "lightgbm": lightgbm.__version__, "numpy": np.__version__, "rows": len(y), "max_abs_diff": float(d.max()),
       "refit_sha256": h(p), "deployed_sha256": h(Path("models/lgbm.txt")), "file_identical": h(p) == h(Path("models/lgbm.txt"))}
a, b = (q.read_text().splitlines() for q in (p, Path("models/lgbm.txt")))
out["differing_lines"] = [[x[:100], z[:100]] for x, z in zip(a, b) if x != z][:10]
out["line_counts"] = [len(a), len(b)]
f = Path("results/r7/verify_refit.json")
res = json.loads(f.read_text()) if f.exists() else {}
res[f"lightgbm {lightgbm.__version__}"] = out
f.write_text(json.dumps(res, indent=1))
print(out)
