from __future__ import annotations

from typing import Any

import numpy as np


def rank_of(predicted: list[str], expected: list[str]) -> int:
    for n, p in enumerate(predicted):
        if p in expected:
            return n + 1
    return 0


def summarize(ranks: list[int], latencies: list[float]) -> dict[str, Any]:
    r = np.array(ranks)
    n = len(r)
    if n == 0:
        return {"n": 0}
    lat = np.array(latencies) if latencies else np.zeros(1)
    return {
        "n": n,
        "top1": round(float(np.mean(r == 1)), 4),
        "recall@3": round(float(np.mean((r >= 1) & (r <= 3))), 4),
        "recall@8": round(float(np.mean((r >= 1) & (r <= 8))), 4),
        "mrr": round(float(np.mean(np.where(r > 0, 1.0 / np.maximum(r, 1), 0.0))), 4),
        "p50_ms": round(float(np.percentile(lat, 50)), 2),
        "p95_ms": round(float(np.percentile(lat, 95)), 2),
    }
