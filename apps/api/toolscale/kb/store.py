from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from toolscale.kb.chunker import chunk_markdown
from toolscale.retrieval.bm25 import BM25Index
from toolscale.retrieval.embedder import Embedder
from toolscale.retrieval.index import rrf
from toolscale.retrieval.reranker import Reranker
from toolscale.retrieval.vectorstore import MemoryStore, VectorStore


def load_markdown(dirs: list[str | Path]) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for d in dirs:
        p = Path(d)
        if not p.exists():
            continue
        for f in sorted(p.rglob("*.md")):
            text = f.read_text(errors="ignore")
            src = text.split("\n", 1)[0].replace("source:", "").strip() if text.startswith("source:") else f.name
            if text.startswith("source:"):
                text = text.split("\n", 1)[1] if "\n" in text else ""
            chunks.extend(chunk_markdown(text, src))
    return chunks


class KnowledgeBase:
    def __init__(self, chunks: list[dict[str, Any]], embedder: Embedder, reranker: Reranker, store: VectorStore | None = None):
        self.chunks = {c["id"]: c for c in chunks}
        self.order = [c["id"] for c in chunks]
        self.embedder = embedder
        self.reranker = reranker
        self.store = store or MemoryStore()
        self.bm25 = BM25Index(self.order, [c["text"] for c in chunks]) if chunks else None

    def build(self, force: bool = False) -> int:
        if not self.order:
            return 0
        if not force and self.store.name != "memory" and self.store.count() >= len(self.order):
            return 0
        self.store.reset()
        vecs = self.embedder.embed_docs([self.chunks[i]["text"] for i in self.order])
        self.store.upsert(self.order, vecs, [{"service": "kb", "source": self.chunks[i]["source"][:200]} for i in self.order])
        return len(self.order)

    def search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        if not self.order or self.bm25 is None:
            return []
        bm = self.bm25.search(query, 30)
        dn = [x for x in self.store.query(self.embedder.embed_query(query), 30) if x[0] in self.chunks]
        fused = rrf([bm, dn])
        cand = sorted(fused, key=lambda i: -fused[i])[:20]
        if not cand:
            return []
        rr = np.asarray(self.reranker.score(query, [self.chunks[i]["text"] for i in cand]), dtype=float) if self.reranker.name != "none" else np.zeros(len(cand))
        base = np.array([fused[i] for i in cand])
        base = (base - base.min()) / (base.max() - base.min() + 1e-9)
        rrn = (rr - rr.min()) / (rr.max() - rr.min() + 1e-9) if rr.max() > rr.min() else np.zeros_like(rr)
        final = 0.5 * rrn + 0.5 * base
        bm_d = dict(bm)
        order = np.argsort(-final)[:k]
        return [{**self.chunks[cand[j]], "score": float(final[j]), "bm25": float(bm_d.get(cand[j], 0.0))} for j in order]


def save_chunks(chunks: list[dict[str, Any]], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(chunks))
