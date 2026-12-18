from __future__ import annotations

import glob
import json
from pathlib import Path

from toolscale.registry.models import clean_text


def build_seed_from_specs(specs_dir: str | Path, out_dir: str | Path) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in sorted(glob.glob(str(Path(specs_dir) / "paypal" / "openapi" / "*.json"))):
        spec = json.loads(Path(f).read_text())
        info = spec.get("info", {})
        name = Path(f).stem
        lines = [f"source: https://developer.paypal.com/docs/api/{name}", f"# {info.get('title', name)}", clean_text(info.get("description"), 4000), ""]
        for path, item in spec.get("paths", {}).items():
            for method, op in item.items():
                if method not in ("get", "post", "put", "patch", "delete") or not isinstance(op, dict):
                    continue
                lines.append(f"## {op.get('summary', op.get('operationId', path))}")
                lines.append(f"{method.upper()} {path}")
                lines.append(clean_text(op.get("description"), 3000))
                req = [p.get("name") for p in op.get("parameters", []) if isinstance(p, dict) and p.get("required") and p.get("name")]
                if req:
                    lines.append("Required parameters: " + ", ".join(req))
                codes = []
                for code, r in (op.get("responses") or {}).items():
                    if isinstance(r, dict) and r.get("description"):
                        codes.append(f"{code}: {clean_text(r['description'], 200)}")
                if codes:
                    lines.append("Responses: " + " ; ".join(codes[:6]))
                lines.append("")
        (out / f"{name}.md").write_text("\n".join(lines))
        n += 1
    return n
