from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolscale.registry.models import ToolSpec, clean_text, slug
from toolscale.registry.schema import infer_schema

VAR_RE = re.compile(r"^(?::([A-Za-z_][\w-]*)|\{\{([\w-]+)\}\})$")


def _desc(value: Any) -> str:
    if isinstance(value, dict):
        return value.get("content", "")
    return value or ""


def _walk(items: list[dict[str, Any]], folders: list[str]):
    for it in items:
        if "item" in it:
            yield from _walk(it["item"], folders + [it.get("name", "")])
        elif "request" in it:
            yield folders, it


def parse_postman(path: str | Path, service: str, base_url: str = "", auth: str = "none") -> list[ToolSpec]:
    col = json.loads(Path(path).read_text())
    if isinstance(col.get("collection"), dict):
        col = col["collection"]
    tools: list[ToolSpec] = []
    seen: dict[str, int] = {}
    for folders, item in _walk(col.get("item", []), []):
        req = item["request"]
        if isinstance(req, str):
            continue
        url = req.get("url", {})
        if isinstance(url, str):
            raw = url
            segs = [s for s in re.sub(r"^\{\{[^}]+\}\}", "", raw).split("?")[0].split("/") if s]
            query_items: list[dict[str, Any]] = []
        else:
            segs = list(url.get("path", []))
            query_items = url.get("query", []) or []
        path_parts: list[str] = []
        path_props: dict[str, Any] = {}
        for s in segs:
            m = VAR_RE.match(s)
            if m:
                name = (m.group(1) or m.group(2)).replace("-", "_")
                path_parts.append("{" + name + "}")
                path_props[name] = {"type": "string"}
            else:
                path_parts.append(s)
        api_path = "/" + "/".join(path_parts)
        query_props = {}
        for q in query_items:
            if q.get("key"):
                query_props[q["key"]] = {"type": "string", "description": clean_text(_desc(q.get("description")), 120)}
        body_example = None
        body_props: dict[str, Any] = {}
        body = req.get("body") or {}
        if body.get("mode") == "raw" and body.get("raw"):
            try:
                body_example = json.loads(body["raw"])
            except (ValueError, TypeError):
                body_example = None
            if isinstance(body_example, dict):
                body_props = infer_schema(body_example).get("properties", {})
        props: dict[str, Any] = {}
        required: list[str] = []
        if path_props:
            props["path"] = {"type": "object", "properties": path_props, "required": list(path_props)}
            required.append("path")
        if query_props:
            props["query"] = {"type": "object", "properties": query_props}
        if body_props:
            props["body"] = {"type": "object", "properties": body_props}
        params: dict[str, Any] = {"type": "object", "properties": props}
        if required:
            params["required"] = required
        group = slug(folders[1] if len(folders) > 1 else (folders[0] if folders else "root")).replace("_", "-")
        name = item.get("name") or req.get("name") or api_path
        base_id = f"{service}.{slug(group)}_{slug(name)}"
        seen[base_id] = seen.get(base_id, 0) + 1
        tid = base_id if seen[base_id] == 1 else f"{base_id}_{seen[base_id]}"
        tools.append(
            ToolSpec(
                id=tid,
                service=service,
                group=group,
                name=name,
                method=req.get("method", "GET").upper(),
                path=api_path,
                base_url=base_url,
                summary=clean_text(name, 160),
                description=clean_text(_desc(req.get("description")), 400),
                params=params,
                auth=auth,
                source=f"postman:{Path(path).name}",
                body_example=body_example if body_example not in (None, {}) else None,
            )
        )
    return tools
