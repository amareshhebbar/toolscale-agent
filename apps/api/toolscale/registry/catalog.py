from __future__ import annotations

import glob
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from toolscale.registry import side_effects
from toolscale.registry.models import ToolSpec
from toolscale.registry.openapi import parse_openapi
from toolscale.registry.postman import parse_postman

INTERNAL_TOOLS: list[dict[str, Any]] = [
    {
        "id": "internal.rag_search",
        "group": "knowledge",
        "name": "rag_search",
        "summary": "Search the knowledge base (product docs, API guides) and answer a how/why/what question with citations",
        "description": "Retrieval augmented generation over PayPal developer docs and API reference. Use for questions about concepts, limits, how something works, error meanings, or guides. Not for account data.",
        "params": {
            "type": "object",
            "properties": {"body": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]}},
            "required": ["body"],
        },
        "examples": ["how do refunds work in paypal", "what does UNPROCESSABLE_ENTITY mean", "explain invoice statuses", "docs about webhooks"],
    },
    {
        "id": "internal.system_search",
        "group": "system",
        "name": "system_search",
        "summary": "Search this system: available tools and capabilities, status and history of my requests, pending confirmations",
        "description": "mode=capabilities lists tools for a topic; mode=requests returns my recent requests with status and results; mode=pending lists actions waiting for my approval.",
        "params": {
            "type": "object",
            "properties": {
                "body": {
                    "type": "object",
                    "properties": {
                        "mode": {"type": "string", "enum": ["capabilities", "requests", "pending"]},
                        "query": {"type": "string"},
                        "limit": {"type": "integer"},
                    },
                    "required": ["mode"],
                }
            },
            "required": ["body"],
        },
        "examples": ["what tools are available for managing invoices", "what is the status of my last request", "what can you do with disputes", "show my recent requests", "anything waiting for my approval"],
    },
    {
        "id": "internal.compute",
        "group": "compute",
        "name": "compute",
        "summary": "Aggregate numbers from an earlier step result: sum, count, avg, min, max over a list with an optional filter",
        "description": "Use after a list call to total amounts, for example total sales volume. from_step is the earlier step id, list_path points to the array, value_path points to the number inside each item.",
        "params": {
            "type": "object",
            "properties": {
                "body": {
                    "type": "object",
                    "properties": {
                        "from_step": {"type": "string"},
                        "list_path": {"type": "string", "description": "dot path to the array in that step result, for example transaction_details"},
                        "value_path": {"type": "string", "description": "dot path to the number inside each item, for example transaction_info.transaction_amount.value"},
                        "op": {"type": "string", "enum": ["sum", "count", "avg", "min", "max"]},
                        "where": {"type": "object", "description": "optional equality filter, dot path to expected value"},
                    },
                    "required": ["from_step", "list_path", "op"],
                }
            },
            "required": ["body"],
        },
        "examples": ["total sales volume", "sum the amounts", "how many transactions", "average invoice amount"],
    },
]


def internal_tools() -> list[ToolSpec]:
    out = []
    for d in INTERNAL_TOOLS:
        out.append(ToolSpec(service="internal", method="POST", path=f"/internal/{d['name']}", auth="internal", source="internal", side_effect="read", **d))
    return out


def load_sources(specs_dir: str | Path) -> dict[str, Any]:
    return yaml.safe_load((Path(specs_dir) / "sources.yaml").read_text())


def parse_all(specs_dir: str | Path, services: list[str] | None = None) -> list[ToolSpec]:
    specs_dir = Path(specs_dir)
    cfg = load_sources(specs_dir)
    by_key: dict[tuple[str, str], ToolSpec] = {}
    postman_only: list[ToolSpec] = []
    order = sorted(cfg["sources"], key=lambda s: 0 if s["kind"] == "openapi" else 1)
    for src in order:
        if services and src["service"] not in services:
            continue
        files: list[str] = []
        for pattern in src["files"]:
            files.extend(sorted(glob.glob(str(specs_dir / pattern))))
        for f in files:
            if src["kind"] == "openapi":
                parsed = parse_openapi(f, src["service"], src.get("base_url", ""), src.get("auth", "none"), src.get("body_type", "json"))
            else:
                parsed = parse_postman(f, src["service"], src.get("base_url", ""), src.get("auth", "none"))
            for t in parsed:
                k = (t.service, t.key)
                if k in by_key:
                    existing = by_key[k]
                    if src["kind"] == "postman":
                        if existing.body_example is None and t.body_example is not None:
                            existing.body_example = t.body_example
                        if "postman" not in existing.source:
                            existing.source += f"+{t.source}"
                    continue
                if src["kind"] == "postman":
                    postman_only.append(t)
                by_key[k] = t
    tools = list(by_key.values())
    ids: dict[str, int] = {}
    for t in tools:
        ids[t.id] = ids.get(t.id, 0) + 1
    dup = {i for i, c in ids.items() if c > 1}
    counter: dict[str, int] = {}
    for t in tools:
        if t.id in dup:
            counter[t.id] = counter.get(t.id, 0) + 1
            if counter[t.id] > 1:
                suffix = Path(t.source.split(":")[-1]).stem.split("_")[-1]
                t.id = f"{t.id}_{suffix}_{counter[t.id]}"
    overrides = side_effects.load_overrides(specs_dir / "side_effects.yaml")
    return side_effects.apply(tools, overrides)


def stable_rank(tool_id: str) -> str:
    return hashlib.sha1(tool_id.encode()).hexdigest()


def select_tier(tools: list[ToolSpec], tier: str, specs_dir: str | Path) -> list[ToolSpec]:
    if tier in ("all", "", None):
        return list(tools)
    if tier.isdigit():
        spec: dict[str, Any] = {"services": ["paypal"], "fill_to": int(tier)}
    else:
        spec = (load_sources(specs_dir).get("tiers") or {}).get(tier)
        if spec is None:
            raise ValueError(f"unknown tier {tier}")
    services = spec.get("services") or []
    groups = spec.get("groups") or []
    base = [t for t in tools if (not services or t.service in services) and (not groups or t.group in groups)]
    fill_to = spec.get("fill_to")
    if fill_to and len(base) < fill_to:
        ids = {t.id for t in base}
        rest = sorted((t for t in tools if t.id not in ids), key=lambda t: stable_rank(t.id))
        base = base + rest[: fill_to - len(base)]
    return base


def save_json(tools: list[ToolSpec], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps([t.model_dump() for t in tools]))


def load_json(path: str | Path) -> list[ToolSpec]:
    return [ToolSpec(**d) for d in json.loads(Path(path).read_text())]
