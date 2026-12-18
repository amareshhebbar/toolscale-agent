from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from toolscale.registry.models import ToolSpec
from toolscale.retrieval.bm25 import BM25Index
from toolscale.retrieval.embedder import Embedder
from toolscale.retrieval.reranker import Reranker
from toolscale.retrieval.router import guess_services
from toolscale.retrieval.vectorstore import MemoryStore, VectorStore

STRATEGIES = ("bm25", "dense", "hybrid", "hybrid_rerank", "full")


@dataclass
class Hit:
    tool: ToolSpec
    score: float
    parts: dict[str, float] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"tool_id": self.tool.id, "service": self.tool.service, "summary": self.tool.summary, "score": round(self.score, 4), **{k: round(v, 4) for k, v in self.parts.items()}}


def rrf(lists: list[list[tuple[str, float]]], weights: list[float] | None = None, k: int = 60) -> dict[str, float]:
    out: dict[str, float] = {}
    weights = weights or [1.0] * len(lists)
    for lst, w in zip(lists, weights):
        for rank, (i, _) in enumerate(lst):
            out[i] = out.get(i, 0.0) + w / (k + rank + 1)
    return out


class ToolIndex:
    def __init__(self, tools: list[ToolSpec], embedder: Embedder, reranker: Reranker, store: VectorStore | None = None):
        self.embedder = embedder
        self.reranker = reranker
        self.store = store or MemoryStore()
        self.set_tools(tools)

    def set_tools(self, tools: list[ToolSpec]) -> None:
        self.tools = {t.id: t for t in tools}
        self.order = [t.id for t in tools]
        self.cards = {t.id: t.card() for t in tools}
        self.services = sorted({t.service for t in tools})
        self.service_arr = np.array([self.tools[i].service for i in self.order])
        self.bm25 = BM25Index(self.order, [self.cards[i] for i in self.order])

    def build(self, force: bool = False) -> int:
        if not force and self.store.count() >= len(self.order) and self.store.name != "memory":
            return 0
        if force or self.store.name == "memory":
            self.store.reset()
        vecs = self.embedder.embed_docs([self.cards[i] for i in self.order])
        metas = [{"service": self.tools[i].service, "group": self.tools[i].group, "side_effect": self.tools[i].side_effect} for i in self.order]
        self.store.upsert(self.order, vecs, metas)
        return len(self.order)

    def catalog(self, max_groups: int = 25) -> dict[str, list[str]]:
        out: dict[str, dict[str, int]] = {}
        for t in self.tools.values():
            out.setdefault(t.service, {})
            out[t.service][t.group] = out[t.service].get(t.group, 0) + 1
        return {s: [g for g, _ in sorted(gs.items(), key=lambda x: -x[1])[:max_groups]] for s, gs in out.items()}

    def search(self, query: str, k: int = 8, strategy: str = "full", services: list[str] | None = None, recall_k: int = 50, exclude_internal: bool = False) -> tuple[list[Hit], dict[str, float]]:
        t0 = time.perf_counter()
        timings: dict[str, float] = {}
        mask = None
        if exclude_internal:
            mask = self.service_arr != "internal"
        lists: list[list[tuple[str, float]]] = []
        weights: list[float] = []
        bm = []
        dn = []
        if strategy in ("bm25", "hybrid", "hybrid_rerank", "full"):
            bm = self.bm25.search(query, recall_k, mask)
            lists.append(bm)
            weights.append(1.0)
        timings["bm25_ms"] = (time.perf_counter() - t0) * 1000
        if strategy in ("dense", "hybrid", "hybrid_rerank", "full"):
            t1 = time.perf_counter()
            qv = self.embedder.embed_query(query)
            dn = self.store.query(qv, recall_k + (5 if exclude_internal else 0))
            if exclude_internal:
                dn = [x for x in dn if self.tools.get(x[0]) and self.tools[x[0]].service != "internal"][:recall_k]
            lists.append(dn)
            weights.append(1.0)
            timings["dense_ms"] = (time.perf_counter() - t1) * 1000
        hint: list[str] = []
        if strategy == "full":
            hint = services if services is not None else guess_services(query, set(self.services))
            if hint:
                t1 = time.perf_counter()
                smask = np.isin(self.service_arr, hint)
                if mask is not None:
                    smask = smask & mask
                lists.append(self.bm25.search(query, recall_k, smask))
                weights.append(1.0)
                lists.append([x for x in self.store.query(qv, recall_k, hint) if x[0] in self.tools])
                weights.append(1.0)
                timings["filter_ms"] = (time.perf_counter() - t1) * 1000
        if strategy == "bm25":
            fused = {i: s for i, s in bm}
        elif strategy == "dense":
            fused = {i: s for i, s in dn}
        else:
            fused = rrf(lists, weights)
        cand = sorted((i for i in fused if i in self.tools), key=lambda i: -fused[i])[: max(recall_k, k)]
        bm_d = dict(bm)
        dn_d = dict(dn)
        hits = [Hit(self.tools[i], fused[i], {"bm25": bm_d.get(i, 0.0), "dense": dn_d.get(i, 0.0)}) for i in cand]
        if strategy in ("hybrid_rerank", "full") and hits and self.reranker.name != "none":
            t1 = time.perf_counter()
            top = hits[:30]
            rs = self.reranker.score(query, [self.cards[h.tool.id] for h in top])
            base = np.array([h.score for h in top])
            base = (base - base.min()) / (base.max() - base.min() + 1e-9)
            rr = np.asarray(rs, dtype=float)
            rr_n = (rr - rr.min()) / (rr.max() - rr.min() + 1e-9) if rr.max() > rr.min() else np.zeros_like(rr)
            alpha = 0.7 if self.reranker.name in ("onnx", "st") else 0.45
            final = alpha * rr_n + (1 - alpha) * base
            for h, f, r in zip(top, final, rr):
                h.parts["rerank"] = float(r)
                h.score = float(f)
            top.sort(key=lambda h: -h.score)
            hits = top + hits[30:]
            timings["rerank_ms"] = (time.perf_counter() - t1) * 1000
        timings["total_ms"] = (time.perf_counter() - t0) * 1000
        if hint:
            timings["service_hint"] = 1.0
        return hits[:k], timings
