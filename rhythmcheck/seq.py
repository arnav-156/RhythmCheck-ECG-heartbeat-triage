"""Round-3 Track A3: bidirectional GRU over per-beat feature sequences (rhythm-state context).

Each record's beats form a sequence of standardised feature vectors; the GRU labels every beat using
~64 beats of context on each side. Trained with torch (training env only); served with the NumPy
forward pass below (no torch at serving). Standardisation statistics come from the training beats.
"""
import numpy as np

CHUNK, STRIDE, HID = 128, 64, 32


def _chunks(n):
    starts = list(range(0, max(n - CHUNK, 0) + 1, STRIDE))
    if starts[-1] + CHUNK < n:
        starts.append(n - CHUNK)
    return starts if n >= CHUNK else [0]


class NumpySeq:
    def __init__(self, a):
        self.a = {k: np.asarray(v, np.float32) for k, v in a.items()}

    @staticmethod
    def _gru(x, Wih, Whh, bih, bhh, reverse=False):
        h = np.zeros(Whh.shape[1], np.float32)
        out = np.zeros((len(x), Whh.shape[1]), np.float32)
        gi_all = x @ Wih.T + bih
        idx = range(len(x) - 1, -1, -1) if reverse else range(len(x))
        H = Whh.shape[1]
        for t in idx:
            gh = Whh @ h + bhh
            gi = gi_all[t]
            r = 1 / (1 + np.exp(-(gi[:H] + gh[:H])))
            z = 1 / (1 + np.exp(-(gi[H:2 * H] + gh[H:2 * H])))
            nn = np.tanh(gi[2 * H:] + r * gh[2 * H:])
            h = (1 - z) * nn + z * h
            out[t] = h
        return out

    def logits_seq(self, x):
        a = self.a
        f = self._gru(x, a["wih_f"], a["whh_f"], a["bih_f"], a["bhh_f"])
        b = self._gru(x, a["wih_b"], a["whh_b"], a["bih_b"], a["bhh_b"], reverse=True)
        return np.concatenate([f, b], 1) @ a["out_w"].T + a["out_b"]

    def predict_proba(self, feats):
        """feats: [n, d] raw per-beat features of ONE record, in beat order."""
        n = len(feats)
        if n == 0:
            return np.zeros((0, self.a["out_b"].shape[0]), np.float32)
        x = ((feats - self.a["mu"]) / self.a["sd"]).astype(np.float32)
        acc, cnt = np.zeros((n, self.a["out_b"].shape[0])), np.zeros(n)
        for s in _chunks(n):
            e = min(s + CHUNK, n)
            z = self.logits_seq(x[s:e])
            z = np.exp(z - z.max(1, keepdims=True))
            acc[s:e] += z / z.sum(1, keepdims=True)
            cnt[s:e] += 1
        return acc / cnt[:, None]


def fit_seq(feats, y, rec, seed=0, epochs=10, weights=None, lr=3e-3):
    """feats/y/rec in record order (records contiguous). Returns NumpySeq."""
    import torch
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    mu, sd = feats.mean(0), feats.std(0) + 1e-6
    x = ((feats - mu) / sd).astype(np.float32)
    seqs = []
    for r in np.unique(rec):
        i = np.where(rec == r)[0]
        for s in _chunks(len(i)):
            seqs.append(i[s:s + CHUNK])
    d, k = x.shape[1], int(weights.shape[0])
    gru = torch.nn.GRU(d, HID, batch_first=True, bidirectional=True)
    out = torch.nn.Linear(2 * HID, k)
    opt = torch.optim.Adam(list(gru.parameters()) + list(out.parameters()), lr=lr)
    lossf = torch.nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32), reduction="sum")
    for _ in range(epochs):
        order = rng.permutation(len(seqs))
        for b in range(0, len(order), 32):
            batch = [seqs[j] for j in order[b:b + 32]]
            L = max(len(s) for s in batch)
            xb = np.zeros((len(batch), L, d), np.float32)
            yb = np.full((len(batch), L), -100, np.int64)
            for j, s in enumerate(batch):
                xb[j, :len(s)], yb[j, :len(s)] = x[s], y[s]
            h, _ = gru(torch.from_numpy(xb))
            z = out(h)
            lossf.ignore_index = -100
            loss = torch.nn.functional.cross_entropy(z.reshape(-1, k), torch.from_numpy(yb).reshape(-1),
                                                     weight=lossf.weight, ignore_index=-100, reduction="sum")
            loss = loss / max(1, int((yb != -100).sum()))
            opt.zero_grad(); loss.backward(); opt.step()
    return export(gru, out, mu, sd)


def export(gru, out, mu, sd):
    sdict = {k_: v.detach().numpy() for k_, v in gru.state_dict().items()}
    return NumpySeq({"wih_f": sdict["weight_ih_l0"], "whh_f": sdict["weight_hh_l0"], "bih_f": sdict["bias_ih_l0"],
                     "bhh_f": sdict["bias_hh_l0"], "wih_b": sdict["weight_ih_l0_reverse"],
                     "whh_b": sdict["weight_hh_l0_reverse"], "bih_b": sdict["bias_ih_l0_reverse"],
                     "bhh_b": sdict["bias_hh_l0_reverse"], "out_w": out.weight.detach().numpy(),
                     "out_b": out.bias.detach().numpy(), "mu": mu, "sd": sd})
