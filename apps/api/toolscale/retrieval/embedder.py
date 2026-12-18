from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize

from toolscale.retrieval.text import tokenize

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder:
    name = "base"
    dim = 0

    def embed_docs(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_docs([text])[0]


class HashEmbedder(Embedder):
    name = "hash"

    def __init__(self, dim: int = 1024):
        self.dim = dim
        half = dim // 2
        self.word = HashingVectorizer(n_features=half, analyzer=lambda t: _word_feats(t), alternate_sign=False, norm=None)
        self.char = HashingVectorizer(n_features=dim - half, analyzer="char_wb", ngram_range=(3, 4), alternate_sign=False, norm=None, lowercase=True)

    def embed_docs(self, texts: list[str]) -> np.ndarray:
        w = normalize(self.word.transform(texts))
        c = normalize(self.char.transform(texts)) * 0.6
        m = normalize(hstack([w, c]).tocsr())
        return m.toarray().astype(np.float32)


def _word_feats(text: str) -> list[str]:
    toks = tokenize(text)
    return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]


class SentenceTransformerEmbedder(Embedder):
    name = "st"

    def __init__(self, model: str):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model, device="cpu")
        self.dim = self.model.get_sentence_embedding_dimension()
        self.prefix = QUERY_PREFIX if "bge" in model.lower() else ""

    def embed_docs(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_docs([self.prefix + text])[0]


class OnnxEmbedder(Embedder):
    name = "onnx"

    def __init__(self, model_dir: str, max_len: int = 256):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        d = Path(model_dir)
        meta = json.loads((d / "toolscale.json").read_text()) if (d / "toolscale.json").exists() else {}
        self.pooling = meta.get("pooling", "cls")
        self.prefix = meta.get("query_prefix", QUERY_PREFIX)
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.tok.enable_truncation(max_len)
        self.tok.enable_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        onnx_file = next((d / n for n in ("model_quantized.onnx", "model.onnx") if (d / n).exists()))
        self.sess = ort.InferenceSession(str(onnx_file), opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.dim = int(meta.get("dim", 384))

    def embed_docs(self, texts: list[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), 32):
            enc = self.tok.encode_batch(texts[i : i + 32])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = self.sess.run(None, feed)[0]
            if self.pooling == "mean":
                m = mask[..., None].astype(np.float32)
                vec = (hidden * m).sum(1) / np.clip(m.sum(1), 1e-6, None)
            else:
                vec = hidden[:, 0]
            out.append(vec / np.linalg.norm(vec, axis=1, keepdims=True))
        return np.vstack(out).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_docs([self.prefix + text])[0]


def get_embedder(kind: str, model: str = "", onnx_dir: str = "") -> Embedder:
    if kind == "auto":
        if onnx_dir and Path(onnx_dir).exists():
            kind = "onnx"
        else:
            kind = "hash"
    if kind == "onnx":
        return OnnxEmbedder(onnx_dir)
    if kind == "st":
        return SentenceTransformerEmbedder(model)
    return HashEmbedder()
