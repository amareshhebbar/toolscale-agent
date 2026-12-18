from __future__ import annotations

from typing import Any

import numpy as np


class VectorStore:
    name = "base"

    def count(self) -> int:
        raise NotImplementedError

    def upsert(self, ids: list[str], vecs: np.ndarray, metas: list[dict[str, Any]]) -> None:
        raise NotImplementedError

    def query(self, vec: np.ndarray, k: int, services: list[str] | None = None) -> list[tuple[str, float]]:
        raise NotImplementedError

    def reset(self) -> None:
        raise NotImplementedError


class MemoryStore(VectorStore):
    name = "memory"

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ids: list[str] = []
        self.services: list[str] = []
        self.mat = np.zeros((0, 0), dtype=np.float32)

    def count(self) -> int:
        return len(self.ids)

    def upsert(self, ids: list[str], vecs: np.ndarray, metas: list[dict[str, Any]]) -> None:
        pos = {i: n for n, i in enumerate(self.ids)}
        new_ids, new_vecs, new_svc = [], [], []
        for i, v, m in zip(ids, vecs, metas):
            if i in pos:
                self.mat[pos[i]] = v
            else:
                new_ids.append(i)
                new_vecs.append(v)
                new_svc.append(m.get("service", ""))
        if new_ids:
            block = np.vstack(new_vecs).astype(np.float32)
            self.mat = block if self.mat.size == 0 else np.vstack([self.mat, block])
            self.ids.extend(new_ids)
            self.services.extend(new_svc)

    def query(self, vec: np.ndarray, k: int, services: list[str] | None = None) -> list[tuple[str, float]]:
        if not self.ids:
            return []
        s = self.mat @ vec.astype(np.float32)
        if services:
            allowed = np.array([x in services for x in self.services])
            s = np.where(allowed, s, -2.0)
        k = min(k, len(s))
        idx = np.argpartition(-s, k - 1)[:k] if k < len(s) else np.arange(len(s))
        idx = idx[np.argsort(-s[idx])]
        return [(self.ids[i], float(s[i])) for i in idx if s[i] > -2.0]


class ChromaStore(VectorStore):
    name = "chroma"

    def __init__(self, collection: str, host: str = "", port: int = 8000, path: str = ""):
        import chromadb

        if host:
            self.client = chromadb.HttpClient(host=host, port=port)
        else:
            self.client = chromadb.PersistentClient(path=path or "./data/chroma")
        self.collection_name = collection
        self.col = self.client.get_or_create_collection(collection, metadata={"hnsw:space": "cosine"})

    def count(self) -> int:
        return self.col.count()

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass
        self.col = self.client.get_or_create_collection(self.collection_name, metadata={"hnsw:space": "cosine"})

    def upsert(self, ids: list[str], vecs: np.ndarray, metas: list[dict[str, Any]]) -> None:
        for i in range(0, len(ids), 500):
            self.col.upsert(ids=ids[i : i + 500], embeddings=vecs[i : i + 500].tolist(), metadatas=metas[i : i + 500])

    def query(self, vec: np.ndarray, k: int, services: list[str] | None = None) -> list[tuple[str, float]]:
        where = None
        if services:
            where = {"service": services[0]} if len(services) == 1 else {"service": {"$in": services}}
        r = self.col.query(query_embeddings=[vec.tolist()], n_results=k, where=where)
        return [(i, 1.0 - float(d)) for i, d in zip(r["ids"][0], r["distances"][0])]


class PineconeStore(VectorStore):
    name = "pinecone"

    def __init__(self, api_key: str, index: str, namespace: str, dim: int, cloud: str = "aws", region: str = "us-east-1"):
        from pinecone import Pinecone, ServerlessSpec

        self.pc = Pinecone(api_key=api_key)
        if not self.pc.has_index(index):
            self.pc.create_index(name=index, dimension=dim, metric="cosine", spec=ServerlessSpec(cloud=cloud, region=region))
        self.index = self.pc.Index(index)
        self.ns = namespace

    def count(self) -> int:
        stats = self.index.describe_index_stats()
        ns = stats.get("namespaces", {}) if isinstance(stats, dict) else getattr(stats, "namespaces", {})
        info = ns.get(self.ns)
        if info is None:
            return 0
        return int(info.get("vector_count", 0) if isinstance(info, dict) else getattr(info, "vector_count", 0))

    def reset(self) -> None:
        try:
            self.index.delete(delete_all=True, namespace=self.ns)
        except Exception:
            pass

    def upsert(self, ids: list[str], vecs: np.ndarray, metas: list[dict[str, Any]]) -> None:
        for i in range(0, len(ids), 200):
            batch = [{"id": a, "values": v.tolist(), "metadata": m} for a, v, m in zip(ids[i : i + 200], vecs[i : i + 200], metas[i : i + 200])]
            self.index.upsert(vectors=batch, namespace=self.ns)

    def query(self, vec: np.ndarray, k: int, services: list[str] | None = None) -> list[tuple[str, float]]:
        flt = {"service": {"$in": services}} if services else None
        r = self.index.query(vector=vec.tolist(), top_k=k, filter=flt, namespace=self.ns, include_metadata=False)
        matches = r["matches"] if isinstance(r, dict) else r.matches
        return [((m["id"] if isinstance(m, dict) else m.id), float(m["score"] if isinstance(m, dict) else m.score)) for m in matches]


def make_store(settings: Any, collection: str, dim: int) -> VectorStore:
    kind = settings.vector_store
    if kind == "pinecone" and not settings.pinecone_api_key:
        import logging

        logging.getLogger("toolscale").warning("VECTOR_STORE=pinecone but PINECONE_API_KEY is empty, using memory store")
        kind = "memory"
    if kind == "chroma":
        return ChromaStore(collection, settings.chroma_host, settings.chroma_port, settings.chroma_path or f"{settings.data_dir}/chroma")
    if kind == "pinecone":
        return PineconeStore(settings.pinecone_api_key, f"{settings.pinecone_index}-{dim}", collection, dim, settings.pinecone_cloud, settings.pinecone_region)
    return MemoryStore()
