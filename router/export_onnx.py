from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from optimum.onnxruntime import ORTModelForFeatureExtraction, ORTModelForSequenceClassification, ORTQuantizer
from optimum.onnxruntime.configuration import AutoQuantizationConfig
from transformers import AutoConfig, AutoTokenizer

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--kind", choices=["retriever", "reranker"], required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--pooling", default="cls")
    a = p.parse_args()
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    cls = ORTModelForFeatureExtraction if a.kind == "retriever" else ORTModelForSequenceClassification
    m = cls.from_pretrained(a.model, export=True)
    m.save_pretrained(out)
    AutoTokenizer.from_pretrained(a.model).save_pretrained(out)
    q = ORTQuantizer.from_pretrained(out)
    q.quantize(save_dir=out, quantization_config=AutoQuantizationConfig.avx2(is_static=False, per_channel=False))
    dim = AutoConfig.from_pretrained(a.model).hidden_size
    meta = {"kind": a.kind, "pooling": a.pooling, "dim": dim, "query_prefix": QUERY_PREFIX if a.kind == "retriever" else ""}
    (out / "toolscale.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps({"out": str(out), **meta, "files": sorted(x.name for x in out.iterdir())}))


if __name__ == "__main__":
    main()
