from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolscale.registry.models import ToolSpec

VERB_MAP = {
    "list": ["list", "show all", "get all"],
    "get": ["get", "show", "look up"],
    "show": ["show", "get", "view"],
    "create": ["create", "make", "add a new"],
    "update": ["update", "change", "edit"],
    "delete": ["delete", "remove"],
    "cancel": ["cancel", "stop"],
    "send": ["send", "email"],
    "search": ["search", "find"],
    "capture": ["capture", "collect"],
    "refund": ["refund", "give money back for"],
}


def template_queries(tool: ToolSpec, n: int = 6) -> list[str]:
    s = re.sub(r"\s+", " ", tool.summary.strip().rstrip(".")).lower()
    words = s.split()
    out = [s]
    if words:
        verb = words[0]
        rest = " ".join(words[1:])
        for alt in VERB_MAP.get(verb, [])[1:]:
            out.append(f"{alt} {rest}".strip())
        out.append(f"i want to {verb} {rest}".strip())
        out.append(f"can you {verb} {rest} in {tool.service}".strip())
    first = tool.description.split(". ")[0].lower().strip()
    if first and len(first) < 140:
        out.append(first)
    seen, uniq = set(), []
    for q in out:
        if q and q not in seen:
            seen.add(q)
            uniq.append(q)
    return uniq[:n]


SYNTH_PROMPT = """You write realistic things a user would type in a chat to trigger one API operation.
Operation: {service} / {group}
Summary: {summary}
Description: {description}
Write {n} short, varied user requests (natural language, different wording, some with concrete values like amounts, emails, ids or dates, some casual). Do not mention the HTTP method or path.
Return JSON: {{"queries": ["..."]}}"""


async def llm_queries(llm: Any, tool: ToolSpec, n: int = 8) -> list[str]:
    prompt = SYNTH_PROMPT.format(service=tool.service, group=tool.group, summary=tool.summary, description=tool.description[:300], n=n)
    data = await llm.json([{"role": "user", "content": prompt}], tier="strong")
    qs = [str(q).strip() for q in data.get("queries", []) if str(q).strip()]
    return qs[:n]


def load_cache(path: str | Path) -> dict[str, list[str]]:
    p = Path(path)
    if not p.exists():
        return {}
    out: dict[str, list[str]] = {}
    for line in p.read_text().splitlines():
        if line.strip():
            d = json.loads(line)
            out[d["tool_id"]] = d["queries"]
    return out


def append_cache(path: str | Path, tool_id: str, queries: list[str]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps({"tool_id": tool_id, "queries": queries}) + "\n")


def attach_examples(tools: list[ToolSpec], cache: dict[str, list[str]], n: int = 8) -> None:
    for t in tools:
        if t.service == "internal" and t.examples:
            continue
        cached = cache.get(t.id)
        t.examples = (cached or template_queries(t))[:n]
