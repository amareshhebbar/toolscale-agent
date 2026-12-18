from __future__ import annotations

from typing import Any

from toolscale.registry.models import clean_text

KEEP = ("type", "enum", "format", "required", "default", "minimum", "maximum", "maxLength", "minLength")


class Resolver:
    def __init__(self, spec: dict[str, Any]):
        self.spec = spec

    def ref(self, ref: str) -> dict[str, Any]:
        if not ref.startswith("#/"):
            return {}
        node: Any = self.spec
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(node, dict) or part not in node:
                return {}
            node = node[part]
        return node if isinstance(node, dict) else {}

    def deref(self, node: Any, seen: tuple[str, ...] = ()) -> tuple[Any, tuple[str, ...]]:
        while isinstance(node, dict) and "$ref" in node:
            ref = node["$ref"]
            if ref in seen:
                return {"type": "object"}, seen
            seen = seen + (ref,)
            node = self.ref(ref)
        return node, seen

    def simplify(self, node: Any, depth: int = 0, max_depth: int = 4, max_props: int = 30, seen: tuple[str, ...] = ()) -> dict[str, Any]:
        node, seen = self.deref(node, seen)
        if not isinstance(node, dict):
            return {}
        for key in ("allOf",):
            if key in node:
                merged: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
                for part in node[key]:
                    sub = self.simplify(part, depth, max_depth, max_props, seen)
                    merged["properties"].update(sub.get("properties", {}))
                    merged["required"].extend(sub.get("required", []))
                    for k in ("description", "enum", "format"):
                        if k in sub and k not in merged:
                            merged[k] = sub[k]
                    if sub.get("type") and sub.get("type") != "object" and not sub.get("properties"):
                        merged["type"] = sub["type"]
                if not merged["required"]:
                    merged.pop("required")
                if not merged["properties"]:
                    merged.pop("properties")
                return merged
        for key in ("oneOf", "anyOf"):
            if key in node:
                options = [o for o in node[key] if self.deref(o, seen)[0].get("type") != "null"] or node[key]
                base = self.simplify(options[0], depth, max_depth, max_props, seen)
                if node.get("description") and "description" not in base:
                    base["description"] = clean_text(node["description"], 160)
                return base
        out: dict[str, Any] = {}
        typ = node.get("type")
        if isinstance(typ, list):
            typ = next((t for t in typ if t != "null"), "string")
        if typ:
            out["type"] = typ
        elif "properties" in node:
            out["type"] = "object"
        for k in KEEP[1:]:
            if k in node:
                val = node[k]
                if k == "enum" and isinstance(val, list):
                    val = val[:25]
                out[k] = val
        desc = clean_text(node.get("description"), 160)
        if desc:
            out["description"] = desc
        if out.get("type") == "object" or "properties" in node:
            props = node.get("properties") or {}
            if depth < max_depth and props:
                out["properties"] = {}
                for name, sub in list(props.items())[:max_props]:
                    sub_d, _ = self.deref(sub, seen)
                    if isinstance(sub_d, dict) and sub_d.get("readOnly"):
                        continue
                    out["properties"][name] = self.simplify(sub, depth + 1, max_depth, max_props, seen)
                if "required" in out:
                    out["required"] = [r for r in out["required"] if r in out["properties"]]
                    if not out["required"]:
                        out.pop("required")
            else:
                out.pop("required", None)
        if out.get("type") == "array" and "items" in node:
            out["items"] = self.simplify(node["items"], depth + 1, max_depth, max_props, seen) if depth < max_depth else {}
        return out


def infer_schema(value: Any, depth: int = 0) -> dict[str, Any]:
    if isinstance(value, dict):
        props = {k: infer_schema(v, depth + 1) for k, v in list(value.items())[:30]} if depth < 4 else {}
        return {"type": "object", "properties": props} if props else {"type": "object"}
    if isinstance(value, list):
        return {"type": "array", "items": infer_schema(value[0], depth + 1) if value else {}}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    return {"type": "string"}
