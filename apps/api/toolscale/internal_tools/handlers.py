from __future__ import annotations

from typing import Any

from toolscale.registry.models import ToolSpec

RAG_PROMPT = """Answer the question using only the context below. Cite sources inline like [1], [2] using the numbers given. If the context does not contain the answer, say you could not find it in the knowledge base.

Question: {q}

Context:
{ctx}

Return JSON: {{"answer": "...", "used": [1, 2]}}"""


def get_path(obj: Any, path: str) -> Any:
    if not path:
        return obj
    cur = obj
    for part in path.split("."):
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
                continue
            except (ValueError, IndexError):
                return None
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def compute(data: Any, list_path: str, value_path: str, op: str, where: dict[str, Any] | None = None) -> dict[str, Any]:
    items = get_path(data, list_path) if list_path else data
    if not isinstance(items, list):
        raise ValueError(f"list_path '{list_path}' did not resolve to a list")
    if where:
        items = [i for i in items if all(str(get_path(i, k)) == str(v) for k, v in where.items())]
    if op == "count":
        return {"op": "count", "result": len(items), "items": len(items)}
    vals = []
    for i in items:
        v = get_path(i, value_path)
        try:
            vals.append(float(v))
        except (TypeError, ValueError):
            continue
    if not vals:
        return {"op": op, "result": 0.0, "items": len(items), "numeric": 0}
    res = {"sum": sum(vals), "avg": sum(vals) / len(vals), "min": min(vals), "max": max(vals)}[op]
    return {"op": op, "result": round(res, 2), "items": len(items), "numeric": len(vals)}


def make_handlers(deps: Any) -> dict[str, Any]:
    async def rag_search(tool: ToolSpec, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        q = (args.get("body") or {}).get("question") or ""
        if not q:
            raise ValueError("question is required")
        hits = deps.kb.search(q, 5)
        if not hits or (hits[0]["bm25"] <= 0 and hits[0]["score"] < 0.2):
            return {"answer": "I could not find this in the knowledge base.", "sources": []}
        ctx_text = "\n\n".join(f"[{n + 1}] ({h['source']}) {h['text'][:1500]}" for n, h in enumerate(hits))
        data = await deps.llm.json([{"role": "user", "content": RAG_PROMPT.format(q=q, ctx=ctx_text)}], tier="fast")
        used = [int(u) for u in data.get("used", []) if str(u).isdigit() and 0 < int(u) <= len(hits)]
        return {"answer": data.get("answer", ""), "sources": [{"n": n + 1, "source": h["source"], "title": h["title"], "score": round(h["score"], 3)} for n, h in enumerate(hits) if not used or n + 1 in used]}

    async def system_search(tool: ToolSpec, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        b = args.get("body") or {}
        mode = b.get("mode", "capabilities")
        query = b.get("query") or ""
        limit = int(b.get("limit") or 10)
        user_id = ctx.get("user_id", "")
        repo = deps.repo_for(user_id)
        if mode == "capabilities":
            hits, _ = deps.index.search(query or "all tools", k=min(max(limit, 5), 25), strategy="full", exclude_internal=True)
            groups: dict[str, list[dict[str, Any]]] = {}
            for h in hits:
                groups.setdefault(f"{h.tool.service}/{h.tool.group}", []).append({"tool_id": h.tool.id, "summary": h.tool.summary, "side_effect": h.tool.side_effect})
            return {"total_tools": len(deps.index.tools), "services": deps.index.services, "matches": groups}
        if mode == "requests":
            runs = await repo.list_runs(user_id, limit=limit + 1)
            current = ctx.get("run_id")
            out = []
            for r in runs:
                if r.id == current:
                    continue
                calls = await repo.tool_calls(r.id)
                out.append({"run_id": r.id, "message": r.message, "status": r.status, "created_at": r.created_at.isoformat(), "answer": (r.answer or "")[:300], "error": r.error, "tools": [{"tool_id": c.tool_id, "status_code": c.status_code, "ok": bool(c.ok)} for c in calls]})
            return {"requests": out[:limit]}
        if mode == "pending":
            pend = await repo.pending_confirmations(user_id)
            return {"pending": [{"confirmation_id": c.id, "run_id": c.run_id, "actions": c.actions, "created_at": c.created_at.isoformat()} for c in pend]}
        raise ValueError("mode must be capabilities, requests or pending")

    async def compute_tool(tool: ToolSpec, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        b = args.get("body") or {}
        results = ctx.get("step_results") or {}
        sid = b.get("from_step", "")
        if sid not in results:
            raise ValueError(f"unknown from_step {sid}; available: {list(results)}")
        return compute(results[sid], b.get("list_path", ""), b.get("value_path", ""), b.get("op", "sum"), b.get("where"))

    return {"rag_search": rag_search, "system_search": system_search, "compute": compute_tool}
