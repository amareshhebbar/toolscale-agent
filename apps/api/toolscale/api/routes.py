from __future__ import annotations

import collections
import json
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from langgraph.types import Command
from pydantic import BaseModel, EmailStr, Field

from toolscale.api.runner import stream_run
from toolscale.api.security import check_password, current_user, hash_password, make_guest_token, make_token
from toolscale.demo.examples import build_examples
from toolscale.demo.seed import load_demo
from toolscale.deps import Deps
from toolscale.observability import enabled
from toolscale.registry.origin import origin_of, source_key, summarize

router = APIRouter()


def deps_of(request: Request) -> Deps:
    return request.app.state.deps


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = None


class Decision(BaseModel):
    approved: bool
    step_ids: list[str] | None = None


class ThreadIn(BaseModel):
    title: str = "New chat"


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    d = deps_of(request)
    return {
        "ok": True,
        "tools": len(d.index.tools),
        "services": d.index.services,
        "embedder": d.index.embedder.name,
        "reranker": d.index.reranker.name,
        "vector_store": d.index.store.name,
        "kb_chunks": len(d.kb.order),
        "llm": {"fast": d.settings.llm_fast, "strong": d.settings.llm_strong, "fallbacks": d.settings.fallbacks},
        "paypal_mode": d.settings.paypal_mode,
        "tracing": enabled(),
    }


@router.post("/auth/signup")
async def signup(body: Credentials, request: Request) -> dict[str, Any]:
    d = deps_of(request)
    if await d.repo.user_by_email(body.email):
        raise HTTPException(409, "email already registered")
    u = await d.repo.create_user(body.email, hash_password(body.password))
    return {"token": make_token(u.id, d.settings.jwt_secret, d.settings.jwt_ttl_minutes), "user": {"id": u.id, "email": u.email}}


@router.post("/auth/login")
async def login(body: Credentials, request: Request) -> dict[str, Any]:
    d = deps_of(request)
    u = await d.repo.user_by_email(body.email)
    if not u or not check_password(body.password, u.password_hash):
        raise HTTPException(401, "invalid email or password")
    return {"token": make_token(u.id, d.settings.jwt_secret, d.settings.jwt_ttl_minutes), "user": {"id": u.id, "email": u.email}}


@router.post("/auth/guest")
async def guest(request: Request) -> dict[str, Any]:
    d = deps_of(request)
    if not d.settings.guest_enabled:
        raise HTTPException(403, "guest mode is disabled")
    token, uid = make_guest_token(d.settings.jwt_secret, d.settings.jwt_ttl_minutes)
    return {"token": token, "user": {"id": uid, "email": "guest", "guest": True}, "notice": "You are not logged in. Your chats are kept only in server memory, not in the database, and are cleared when the server restarts."}


@router.get("/auth/me")
async def me(request: Request, user_id: str = Depends(current_user)) -> dict[str, Any]:
    d = deps_of(request)
    u = await d.repo_for(user_id).user_by_id(user_id)
    if not u:
        raise HTTPException(401, "unknown user")
    return {"id": u.id, "email": u.email, "guest": d.is_guest(user_id)}


@router.get("/examples")
async def examples(request: Request) -> dict[str, Any]:
    d = deps_of(request)
    demo = await load_demo(d)
    return {"paypal_mode": d.settings.paypal_mode, "groups": build_examples(demo), "demo_data": {k: demo.get(k) for k in ("draft_invoices", "sent_invoices", "captures", "created_at")}}


@router.get("/threads")
async def threads(request: Request, user_id: str = Depends(current_user)) -> list[dict[str, Any]]:
    rows = await deps_of(request).repo_for(user_id).list_threads(user_id)
    return [{"id": t.id, "title": t.title, "updated_at": t.updated_at} for t in rows]


@router.post("/threads")
async def new_thread(body: ThreadIn, request: Request, user_id: str = Depends(current_user)) -> dict[str, Any]:
    t = await deps_of(request).repo_for(user_id).create_thread(user_id, body.title)
    return {"id": t.id, "title": t.title}


@router.delete("/threads/{thread_id}")
async def del_thread(thread_id: str, request: Request, user_id: str = Depends(current_user)) -> dict[str, bool]:
    if not await deps_of(request).repo_for(user_id).delete_thread(user_id, thread_id):
        raise HTTPException(404, "thread not found")
    return {"ok": True}


@router.get("/threads/{thread_id}/messages")
async def messages(thread_id: str, request: Request, user_id: str = Depends(current_user)) -> dict[str, Any]:
    d = deps_of(request)
    if not await d.repo_for(user_id).get_thread(user_id, thread_id):
        raise HTTPException(404, "thread not found")
    state = await d.graph_for(user_id).aget_state({"configurable": {"thread_id": f"{user_id}:{thread_id}"}})
    pend = [c for c in await d.repo_for(user_id).pending_confirmations(user_id) if c.thread_id == thread_id]
    return {"messages": (state.values or {}).get("messages", []), "pending": [{"confirmation_id": c.id, "run_id": c.run_id, "actions": c.actions} for c in pend]}


async def rate_limit(d: Deps, user_id: str) -> None:
    n = await d.cache.incr(f"rl:{user_id}:{int(time.time() // 60)}", ttl=70)
    if n > d.settings.rate_limit_per_minute:
        raise HTTPException(429, "rate limit exceeded, try again in a minute")


def streaming(gen) -> StreamingResponse:
    return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/chat")
async def chat(body: ChatIn, request: Request, user_id: str = Depends(current_user)) -> StreamingResponse:
    d = deps_of(request)
    await rate_limit(d, user_id)
    if body.thread_id:
        thread = await d.repo_for(user_id).get_thread(user_id, body.thread_id)
        if not thread:
            raise HTTPException(404, "thread not found")
    else:
        thread = await d.repo_for(user_id).create_thread(user_id, body.message[:60])
    pend = [c for c in await d.repo_for(user_id).pending_confirmations(user_id) if c.thread_id == thread.id]
    for c in pend:
        await d.repo_for(user_id).decide_confirmation(c.id, "expired")
        await d.repo_for(user_id).update_run(c.run_id, status="cancelled", error="superseded by a new message")
    await d.repo_for(user_id).touch_thread(thread.id, body.message[:60])
    run = await d.repo_for(user_id).create_run(user_id, thread.id, body.message)
    payload = {"messages": [{"role": "user", "content": body.message}], "user_id": user_id, "run_id": run.id, "today": ""}
    return streaming(stream_run(d, user_id, thread.id, run.id, payload, body.message))


@router.post("/confirmations/{cid}")
async def decide(cid: str, body: Decision, request: Request, user_id: str = Depends(current_user)) -> StreamingResponse:
    d = deps_of(request)
    c = await d.repo_for(user_id).get_confirmation(user_id, cid)
    if not c:
        raise HTTPException(404, "confirmation not found")
    if c.status != "pending":
        raise HTTPException(409, f"confirmation already {c.status}")
    await d.repo_for(user_id).decide_confirmation(cid, "approved" if body.approved else "rejected")
    await d.repo_for(user_id).update_run(c.run_id, status="running")
    cmd = Command(resume={"approved": body.approved, "step_ids": body.step_ids})
    return streaming(stream_run(d, user_id, c.thread_id, c.run_id, cmd, "approval" if body.approved else "rejection"))


@router.get("/confirmations")
async def pending(request: Request, user_id: str = Depends(current_user)) -> list[dict[str, Any]]:
    rows = await deps_of(request).repo_for(user_id).pending_confirmations(user_id)
    return [{"confirmation_id": c.id, "run_id": c.run_id, "thread_id": c.thread_id, "actions": c.actions} for c in rows]


@router.get("/runs")
async def runs(request: Request, limit: int = 20, thread_id: str | None = None, user_id: str = Depends(current_user)) -> list[dict[str, Any]]:
    rows = await deps_of(request).repo_for(user_id).list_runs(user_id, min(limit, 100), thread_id)
    return [{"id": r.id, "thread_id": r.thread_id, "message": r.message, "status": r.status, "latency_ms": r.latency_ms, "created_at": r.created_at} for r in rows]


@router.get("/runs/{run_id}")
async def run_detail(run_id: str, request: Request, user_id: str = Depends(current_user)) -> dict[str, Any]:
    d = deps_of(request)
    r = await d.repo_for(user_id).get_run(user_id, run_id)
    if not r:
        raise HTTPException(404, "run not found")
    calls = await d.repo_for(user_id).tool_calls(run_id)
    return {"id": r.id, "message": r.message, "status": r.status, "answer": r.answer, "error": r.error, "plan": r.plan, "latency_ms": r.latency_ms, "trace_id": r.trace_id, "tool_calls": [{"step_id": c.step_id, "tool_id": c.tool_id, "args": c.args, "status_code": c.status_code, "ok": bool(c.ok), "error": c.error, "latency_ms": c.latency_ms, "attempt": c.attempt} for c in calls]}


@router.get("/tools")
async def tools(request: Request, q: str = "", service: str = "", side_effect: str = "", origin: str = "", limit: int = 50, offset: int = 0) -> dict[str, Any]:
    d = deps_of(request)
    limit = max(1, min(limit, 200))

    def keep(t: Any) -> bool:
        return (not side_effect or t.side_effect == side_effect) and (not origin or origin_of(t) == origin)

    def row(t: Any) -> dict[str, Any]:
        return {**t.compact(), "method": t.method, "path": t.path, "origin": origin_of(t), "source": source_key(t)}

    if q:
        hits, timings = d.index.search(q, k=limit, strategy="full", services=[service] if service else None)
        items = [{**row(h.tool), "score": round(h.score, 4)} for h in hits if keep(h.tool)]
        return {"items": items, "total": len(items), "timings": timings}
    rows = [t for t in d.index.tools.values() if (not service or t.service == service) and keep(t)]
    rank = {"given": 0, "built": 1, "added": 2}
    rows.sort(key=lambda t: (rank.get(origin_of(t), 3), t.service, t.group, t.id))
    return {"items": [row(t) for t in rows[offset : offset + limit]], "total": len(rows)}


@router.get("/tools/sources")
async def tool_sources(request: Request) -> dict[str, Any]:
    return summarize(deps_of(request).index.tools.values())


@router.get("/tools/stats")
async def tool_stats(request: Request) -> dict[str, Any]:
    d = deps_of(request)
    by_service = collections.Counter(t.service for t in d.index.tools.values())
    by_effect = collections.Counter(t.side_effect for t in d.index.tools.values())
    groups = collections.Counter(f"{t.service}/{t.group}" for t in d.index.tools.values())
    return {"total": len(d.index.tools), "by_service": by_service, "by_side_effect": by_effect, "groups": len(groups)}


@router.get("/tools/{tool_id}")
async def tool_detail(tool_id: str, request: Request) -> dict[str, Any]:
    t = deps_of(request).index.tools.get(tool_id)
    if not t:
        raise HTTPException(404, "tool not found")
    return {**t.model_dump(), "origin": origin_of(t), "source_key": source_key(t)}


@router.get("/cache/stats")
async def cache_stats(request: Request) -> dict[str, Any]:
    d = deps_of(request)
    return {**(await d.cache.stats()), "max_mb": d.settings.redis_max_mb}


@router.get("/eval/results")
async def eval_results(request: Request) -> dict[str, Any]:
    p = Path(deps_of(request).settings.eval_dir) / "results" / "latest.json"
    if not p.exists():
        return {"available": False}
    return {"available": True, **json.loads(p.read_text())}
