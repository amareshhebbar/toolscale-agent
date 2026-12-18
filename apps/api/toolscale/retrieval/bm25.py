from __future__ import annotations

import numpy as np
from rank_bm25 import BM25Okapi

from toolscale.retrieval.text import tokenize


class BM25Index:
    def __init__(self, ids: list[str], texts: list[str]):
        self.ids = ids
        self.pos = {i: n for n, i in enumerate(ids)}
        self.bm25 = BM25Okapi([tokenize(t) or ["_"] for t in texts])

    def scores(self, query: str) -> np.ndarray:
        toks = tokenize(query)
        if not toks:
            return np.zeros(len(self.ids))
        return np.asarray(self.bm25.get_scores(toks))

    def search(self, query: str, k: int, mask: np.ndarray | None = None) -> list[tuple[str, float]]:
        s = self.scores(query)
        if mask is not None:
            s = np.where(mask, s, -1.0)
        k = min(k, len(s))
        idx = np.argpartition(-s, k - 1)[:k] if k < len(s) else np.arange(len(s))
        idx = idx[np.argsort(-s[idx])]
        return [(self.ids[i], float(s[i])) for i in idx if s[i] > 0]
