from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from toolscale.registry.models import ToolSpec

TASK_COLLECTION = "https://www.postman.com/paypal/paypal-public-api-workspace/collection/ujhlb45/paypal-apis"

SOURCES: list[dict[str, Any]] = [
    {
        "key": "task",
        "origin": "given",
        "label": "PayPal Postman collection",
        "note": "The collection linked in the task. Every request in it became one tool. Calls go to the real PayPal sandbox.",
        "code": "apps/api/toolscale/registry/postman.py",
        "url": TASK_COLLECTION,
    },
    {
        "key": "paypal_openapi",
        "origin": "added",
        "label": "PayPal official OpenAPI specs",
        "note": "PayPal's own specs. Used to give the collection requests full argument schemas, plus PayPal calls the collection does not have.",
        "code": "apps/api/toolscale/registry/openapi.py",
        "url": "https://github.com/paypal/paypal-rest-api-specifications",
    },
    {
        "key": "stripe",
        "origin": "added",
        "label": "Stripe OpenAPI",
        "note": "Added to test search at thousands of tools. Calls go to a server that answers from the spec's schemas.",
        "code": "apps/api/toolscale/registry/openapi.py",
        "url": "https://github.com/stripe/openapi",
    },
    {
        "key": "github",
        "origin": "added",
        "label": "GitHub REST OpenAPI",
        "note": "Added to test search at thousands of tools. Calls go to a server that answers from the spec's schemas.",
        "code": "apps/api/toolscale/registry/openapi.py",
        "url": "https://github.com/github/rest-api-description",
    },
    {
        "key": "twilio",
        "origin": "added",
        "label": "Twilio OpenAPI",
        "note": "Added to test search at thousands of tools. Calls go to a server that answers from the spec's schemas.",
        "code": "apps/api/toolscale/registry/openapi.py",
        "url": "https://github.com/twilio/twilio-oai",
    },
    {
        "key": "slack",
        "origin": "added",
        "label": "Slack Web API OpenAPI",
        "note": "Added to test search at thousands of tools. Calls go to a server that answers from the spec's schemas.",
        "code": "apps/api/toolscale/registry/openapi.py",
        "url": "https://github.com/slackapi/slack-api-specs",
    },
    {
        "key": "internal",
        "origin": "built",
        "label": "Built in tools",
        "note": "rag_search answers from PayPal docs. system_search answers about tools, your past requests and pending approvals. compute does math on results. The first two are asked for in the task.",
        "code": "apps/api/toolscale/internal_tools/handlers.py",
        "url": "",
    },
]


def source_key(t: ToolSpec) -> str:
    if t.service == "internal":
        return "internal"
    if t.service == "paypal":
        return "task" if "postman" in t.source else "paypal_openapi"
    return t.service


def origin_of(t: ToolSpec) -> str:
    k = source_key(t)
    for s in SOURCES:
        if s["key"] == k:
            return s["origin"]
    return "added"


def summarize(tools: Iterable[ToolSpec]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for t in tools:
        k = source_key(t)
        counts[k] = counts.get(k, 0) + 1
    rows = [{**s, "tools": counts.get(s["key"], 0)} for s in SOURCES]
    rows = [r for r in rows if r["tools"]]
    by_origin: dict[str, int] = {}
    for r in rows:
        by_origin[r["origin"]] = by_origin.get(r["origin"], 0) + r["tools"]
    return {"sources": rows, "by_origin": by_origin, "total": sum(counts.values())}
