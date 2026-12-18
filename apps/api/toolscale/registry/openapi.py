from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from toolscale.registry.models import ToolSpec, clean_text, slug
from toolscale.registry.schema import Resolver

METHODS = ("get", "post", "put", "patch", "delete")
SKIP_HEADERS = {"authorization", "content-type", "accept", "paypal-request-id", "prefer", "paypal-partner-attribution-id", "paypal-auth-assertion", "paypal-client-metadata-id"}


def _group(op: dict[str, Any], path: str) -> str:
    tags = op.get("tags") or []
    if tags:
        return slug(tags[0]).replace("_", "-")
    parts = [p for p in path.split("/") if p and not p.startswith("{")]
    parts = [p for p in parts if not (p.startswith("v") and p[1:].replace(".", "").isdigit()) and not p.isdigit()]
    return slug(parts[0]).replace("_", "-") if parts else "root"


def _part(props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    part: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        part["required"] = required
    return part


def parse_openapi(path: str | Path, service: str, base_url: str = "", auth: str = "none", body_type: str = "json") -> list[ToolSpec]:
    spec = json.loads(Path(path).read_text())
    res = Resolver(spec)
    swagger2 = str(spec.get("swagger", "")).startswith("2")
    if swagger2:
        scheme = (spec.get("schemes") or ["https"])[0]
        spec_base = f"{scheme}://{spec.get('host', '')}{spec.get('basePath', '')}".rstrip("/") if spec.get("host") else ""
    else:
        servers = spec.get("servers") or []
        spec_base = servers[0].get("url", "") if servers else ""
    if "{" in spec_base:
        spec_base = ""
    tools: list[ToolSpec] = []
    for p, item in (spec.get("paths") or {}).items():
        item, _ = res.deref(item)
        if not isinstance(item, dict):
            continue
        item_servers = item.get("servers") or []
        item_base = item_servers[0].get("url", "") if item_servers else ""
        shared = item.get("parameters", [])
        for method in METHODS:
            op = item.get(method)
            if not isinstance(op, dict):
                continue
            parts: dict[str, dict[str, Any]] = {"path": {}, "query": {}, "body": {}}
            reqs: dict[str, list[str]] = {"path": [], "query": [], "body": []}
            op_body_type = body_type
            body_schema: dict[str, Any] | None = None
            for prm in list(shared) + list(op.get("parameters", [])):
                prm, _ = res.deref(prm)
                if not isinstance(prm, dict):
                    continue
                loc = prm.get("in")
                name = prm.get("name", "")
                if loc == "header" and name.lower() in SKIP_HEADERS:
                    continue
                if loc == "body":
                    body_schema = res.simplify(prm.get("schema", {}))
                    continue
                if loc == "formData":
                    op_body_type = "form"
                    sch = {k: v for k, v in prm.items() if k in ("type", "enum", "format", "default")}
                    sch["description"] = clean_text(prm.get("description"), 160)
                    parts["body"][name] = sch
                    if prm.get("required"):
                        reqs["body"].append(name)
                    continue
                if loc not in ("path", "query"):
                    continue
                sch = res.simplify(prm.get("schema", {})) if "schema" in prm else {k: v for k, v in prm.items() if k in ("type", "enum", "format", "default")}
                if prm.get("description"):
                    sch["description"] = clean_text(prm["description"], 160)
                parts[loc][name] = sch
                if prm.get("required") or loc == "path":
                    reqs[loc].append(name)
            rb = op.get("requestBody")
            if rb:
                rb, _ = res.deref(rb)
                content = rb.get("content", {}) if isinstance(rb, dict) else {}
                ctype = next((c for c in content if "json" in c), None) or next((c for c in content if "form" in c), None)
                if ctype:
                    op_body_type = "json" if "json" in ctype else "form"
                    body_schema = res.simplify(content[ctype].get("schema", {}))
            if body_schema:
                if body_schema.get("type") in (None, "object") and "properties" in body_schema:
                    parts["body"].update(body_schema["properties"])
                    reqs["body"].extend(body_schema.get("required", []))
                elif body_schema:
                    parts["body"]["_raw"] = body_schema
                    if rb and rb.get("required"):
                        reqs["body"].append("_raw")
            props: dict[str, Any] = {}
            top_req: list[str] = []
            for k in ("path", "query", "body"):
                if parts[k]:
                    props[k] = _part(parts[k], reqs[k])
                    if reqs[k]:
                        top_req.append(k)
            params: dict[str, Any] = {"type": "object", "properties": props}
            if top_req:
                params["required"] = top_req
            resp_schema: dict[str, Any] = {}
            for code in ("200", "201", "202", "default"):
                r = (op.get("responses") or {}).get(code)
                if not r:
                    continue
                r, _ = res.deref(r)
                if swagger2:
                    sch = r.get("schema")
                else:
                    cont = r.get("content", {}) if isinstance(r, dict) else {}
                    ct = next((c for c in cont if "json" in c), None)
                    sch = cont[ct].get("schema") if ct else None
                if sch:
                    resp_schema = res.simplify(sch, max_depth=3, max_props=15)
                    break
            op_id = op.get("operationId") or f"{method}_{p}"
            tools.append(
                ToolSpec(
                    id=f"{service}.{slug(op_id)}",
                    service=service,
                    group=_group(op, p),
                    name=op_id,
                    method=method.upper(),
                    path=p,
                    base_url=item_base or spec_base or base_url,
                    summary=clean_text(op.get("summary") or op_id, 160),
                    description=clean_text(op.get("description"), 400),
                    params=params,
                    response_schema=resp_schema,
                    body_type=op_body_type,
                    auth=auth,
                    source=f"openapi:{Path(path).name}",
                )
            )
    return tools
