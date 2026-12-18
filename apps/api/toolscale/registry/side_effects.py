from __future__ import annotations

import re
from pathlib import Path

import yaml

from toolscale.registry.models import ToolSpec

MONEY_WORDS = re.compile(r"(refund|capture|payout|authorize|reauthorize|charge|transfer|withdraw|pay(?:ment)?s?$|/pay\b|send-money|disburse|top.?up)", re.I)
DESTRUCTIVE_WORDS = re.compile(r"(cancel|void|deactivate|suspend|revoke|terminate|close|archive|remove|delete|deny|accept-claim)", re.I)


def classify(tool: ToolSpec) -> str:
    method = tool.method.upper()
    tail = tool.path.lower()
    text = f"{tool.path} {tool.name}"
    if method == "GET" or method == "HEAD":
        return "read"
    if method == "DELETE":
        return "destructive"
    if "search" in tail.split("/")[-1] or tail.endswith("-lookup") or "find-eligible" in tail:
        return "read"
    if MONEY_WORDS.search(text):
        return "money"
    if DESTRUCTIVE_WORDS.search(tail.split("/")[-1]) or DESTRUCTIVE_WORDS.search(tool.name.split(".")[-1]):
        return "destructive"
    return "write"


def load_overrides(path: str | Path) -> dict[str, str]:
    p = Path(path)
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text()) or {}
    return {str(k): str(v) for k, v in (data.get("overrides") or {}).items()}


def apply(tools: list[ToolSpec], overrides: dict[str, str]) -> list[ToolSpec]:
    for t in tools:
        t.side_effect = overrides.get(t.id, classify(t))
    return tools
