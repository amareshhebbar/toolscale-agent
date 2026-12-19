from __future__ import annotations

import json
import time
from typing import Any, AsyncIterator

from toolscale.deps import Deps
from toolscale.observability import flush, root_trace


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str, ensure_ascii=False)}\n\n"


def run_status(plan: list[dict[str, Any]]) -> str:
    if not plan:
        return "completed"
    st = [s["status"] for s in plan]
    if all(x == "cancelled" for x in st):
        return "cancelled"
    if any(x in ("failed", "cancelled", "skipped") for x in st):
        return "partial" if any(x == "done" for x in st) else "failed"
    if any(x == "clarify" for x in st):
        return "needs_input"
    return "completed"


async def stream_run(deps: Deps, user_id: str, thread_id: str, run_id: str, payload: Any, message: str = "") -> AsyncIterator[str]:
    repo = deps.repo_for(user_id)
    graph = deps.graph_for(user_id)
    config = {"configurable": {"thread_id": f"{user_id}:{thread_id}"}, "recursion_limit": 80}
    t0 = time.perf_counter()
    yield sse("run", {"run_id": run_id, "thread_id": thread_id, "guest": deps.is_guest(user_id)})
    interrupted = None
    tracer = root_trace("chat_run", {"message": message, "run_id": run_id, "guest": deps.is_guest(user_id)}, deps.settings.public_traces)
    holder = tracer.__enter__()
    try:
        async for mode, chunk in graph.astream(payload, config, stream_mode=["custom", "updates"]):
            if mode == "custom" and isinstance(chunk, dict):
                yield sse(chunk.get("event", "event"), chunk)
            elif mode == "updates" and isinstance(chunk, dict) and "__interrupt__" in chunk:
                intr = chunk["__interrupt__"]
                interrupted = intr[0].value if isinstance(intr, (list, tuple)) else getattr(intr, "value", intr)
        state = await graph.aget_state(config)
        values = state.values or {}
        latency = int((time.perf_counter() - t0) * 1000)
        await holder.share(deps.settings.public_traces)
        links = holder.links()
        if state.next and interrupted:
            conf = await repo.create_confirmation(run_id, user_id, thread_id, interrupted.get("actions", []))
            await repo.update_run(run_id, status="awaiting_confirmation", plan=values.get("plan", []), latency_ms=latency, trace_id=holder.langfuse_id)
            yield sse("confirmation_required", {"confirmation_id": conf.id, "run_id": run_id, "actions": interrupted.get("actions", [])})
            yield sse("done", {"run_id": run_id, "status": "awaiting_confirmation", "latency_ms": latency, "trace_links": links})
            return
        plan = values.get("plan", [])
        status = run_status(plan)
        await repo.update_run(run_id, status=status, answer=values.get("final", ""), plan=plan, latency_ms=latency, trace_id=holder.langfuse_id)
        await repo.touch_thread(thread_id)
        yield sse("done", {"run_id": run_id, "status": status, "answer": values.get("final", ""), "latency_ms": latency, "trace_links": links})
    except Exception as e:
        await repo.update_run(run_id, status="failed", error=f"{type(e).__name__}: {e}"[:2000], latency_ms=int((time.perf_counter() - t0) * 1000))
        yield sse("error", {"run_id": run_id, "error": f"{type(e).__name__}: {e}"[:500]})
        yield sse("done", {"run_id": run_id, "status": "failed", "trace_links": holder.links()})
    finally:
        tracer.__exit__(None, None, None)
        flush()
