from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from toolscale.retrieval.text import tokenize


class Reranker:
    name = "none"

    def score(self, query: str, docs: list[str]) -> np.ndarray:
        return np.zeros(len(docs))


class LexicalReranker(Reranker):
    name = "lexical"

    def score(self, query: str, docs: list[str]) -> np.ndarray:
        q = set(tokenize(query))
        if not q:
            return np.zeros(len(docs))
        out = []
        for d in docs:
            head = d.split("\n", 1)[0]
            ht = set(tokenize(head))
            dt = set(tokenize(d))
            out.append(2.0 * len(q & ht) / len(q) + 0.5 * len(q & dt) / len(q))
        return np.asarray(out)


class CrossEncoderReranker(Reranker):
    name = "st"

    def __init__(self, model: str):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model, device="cpu")

    def score(self, query: str, docs: list[str]) -> np.ndarray:
        return np.asarray(self.model.predict([(query, d) for d in docs], batch_size=32, show_progress_bar=False))


class OnnxReranker(Reranker):
    name = "onnx"

    def __init__(self, model_dir: str, max_len: int = 256):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        d = Path(model_dir)
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.tok.enable_truncation(max_len)
        self.tok.enable_padding()
        onnx_file = next((d / n for n in ("model_quantized.onnx", "model.onnx") if (d / n).exists()))
        self.sess = ort.InferenceSession(str(onnx_file), providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.meta = json.loads((d / "toolscale.json").read_text()) if (d / "toolscale.json").exists() else {}

    def score(self, query: str, docs: list[str]) -> np.ndarray:
        enc = self.tok.encode_batch([(query, d) for d in docs])
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.inputs:
            feed["token_type_ids"] = np.array([e.type_ids for e in enc], dtype=np.int64)
        logits = self.sess.run(None, feed)[0]
        return logits[:, 0] if logits.ndim == 2 else logits


def get_reranker(kind: str, model: str = "", onnx_dir: str = "") -> Reranker:
    if kind == "auto":
        kind = "onnx" if onnx_dir and Path(onnx_dir).exists() else "lexical"
    if kind == "onnx":
        return OnnxReranker(onnx_dir)
    if kind == "st":
        return CrossEncoderReranker(model)
    if kind == "lexical":
        return LexicalReranker()
    return Reranker()
