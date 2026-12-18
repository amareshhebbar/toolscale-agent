from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def clean_text(text: str | None, limit: int = 400) -> str:
    if not text:
        return ""
    text = TAG_RE.sub(" ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = WS_RE.sub(" ", text).strip()
    return text[:limit]


class ToolSpec(BaseModel):
    id: str
    service: str
    group: str
    name: str
    method: str
    path: str
    base_url: str = ""
    summary: str = ""
    description: str = ""
    params: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    response_schema: dict[str, Any] = Field(default_factory=dict)
    body_type: str = "json"
    side_effect: str = "read"
    auth: str = "none"
    source: str = ""
    body_example: Any = None
    examples: list[str] = Field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.method.upper()} {normalize_path(self.path)}"

    def card(self) -> str:
        props = self.params.get("properties", {})
        names: list[str] = []
        for part in ("path", "query", "body"):
            names.extend(list(props.get(part, {}).get("properties", {}).keys())[:12])
        lines = [
            f"{self.service} {self.group.replace('-', ' ')}: {self.summary}",
            f"{self.method.upper()} {self.path}",
            self.description[:300],
            "params: " + ", ".join(names[:24]),
        ]
        if self.examples:
            lines.append("examples: " + " | ".join(self.examples[:8]))
        return "\n".join(x for x in lines if x)

    def compact(self) -> dict[str, Any]:
        return {"tool_id": self.id, "service": self.service, "group": self.group, "summary": self.summary, "side_effect": self.side_effect}

    def prompt_view(self, max_chars: int = 3500) -> str:
        view = {
            "tool_id": self.id,
            "summary": self.summary,
            "description": self.description[:300],
            "method": self.method.upper(),
            "path": self.path,
            "side_effect": self.side_effect,
            "args_schema": self.params,
        }
        if self.body_example not in (None, "", {}):
            view["body_example"] = self.body_example
        text = json.dumps(view, ensure_ascii=False)
        if len(text) > max_chars:
            view.pop("body_example", None)
            text = json.dumps(view, ensure_ascii=False)
        if len(text) > max_chars:
            view["args_schema"] = shallow_schema(self.params)
            text = json.dumps(view, ensure_ascii=False)
        return text[:max_chars]


def normalize_path(path: str) -> str:
    path = re.sub(r"\{[^}]+\}", "{}", path)
    path = re.sub(r":[A-Za-z_][A-Za-z0-9_]*", "{}", path)
    path = re.sub(r"\{\{[^}]+\}\}", "{}", path)
    return path.rstrip("/") or "/"


def shallow_schema(schema: dict[str, Any], depth: int = 0) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return {}
    out: dict[str, Any] = {k: schema[k] for k in ("type", "required", "enum") if k in schema}
    if depth >= 2:
        return out
    if "properties" in schema:
        out["properties"] = {k: shallow_schema(v, depth + 1) for k, v in list(schema["properties"].items())[:20]}
    if "items" in schema:
        out["items"] = shallow_schema(schema["items"], depth + 1)
    return out


def slug(text: str) -> str:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    text = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_").lower()
    return text or "op"
