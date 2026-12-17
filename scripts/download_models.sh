#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
pip install -q "huggingface_hub>=0.23"
python3 - <<PY
from huggingface_hub import snapshot_download
for name in ("retriever-onnx", "reranker-onnx"):
    snapshot_download(repo_id=f"AmareshHebbar/toolscale-{name}", local_dir=f"$ROOT/models/{name}")
    print("downloaded", name)
PY
