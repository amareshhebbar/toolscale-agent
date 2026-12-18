from __future__ import annotations

import functools
import inspect
import os
from typing import Any, Callable

_LANGFUSE = bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))
_LANGSMITH = bool(os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY")) and os.getenv("LANGSMITH_TRACING", os.getenv("LANGCHAIN_TRACING_V2", "")).lower() == "true"


def enabled() -> dict[str, bool]:
    return {"langfuse": _LANGFUSE, "langsmith": _LANGSMITH}


def traced(name: str, kind: str = "span") -> Callable:
    def deco(fn: Callable) -> Callable:
        wrapped = fn
        if _LANGSMITH:
            try:
                from langsmith import traceable

                run_type = {"generation": "llm", "tool": "tool", "retriever": "retriever"}.get(kind, "chain")
                wrapped = traceable(name=name, run_type=run_type)(wrapped)
            except Exception:
                pass
        if _LANGFUSE:
            try:
                from langfuse import observe

                wrapped = observe(name=name, as_type=kind if kind in ("generation", "tool", "retriever", "agent", "chain", "span") else "span")(wrapped)
            except Exception:
                pass
        if wrapped is fn:
            return fn
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def aw(*a: Any, **k: Any) -> Any:
                return await wrapped(*a, **k)
            return aw

        @functools.wraps(fn)
        def sw(*a: Any, **k: Any) -> Any:
            return wrapped(*a, **k)
        return sw

    return deco


def current_trace_id() -> str:
    if not _LANGFUSE:
        return ""
    try:
        from langfuse import get_client

        return get_client().get_current_trace_id() or ""
    except Exception:
        return ""


def trace_url(trace_id: str) -> str:
    if not trace_id or not _LANGFUSE:
        return ""
    try:
        from langfuse import get_client

        return get_client().get_trace_url(trace_id=trace_id) or ""
    except Exception:
        host = os.getenv("LANGFUSE_HOST", os.getenv("LANGFUSE_BASE_URL", ""))
        return f"{host}/trace/{trace_id}" if host else ""


def flush() -> None:
    if _LANGFUSE:
        try:
            from langfuse import get_client

            get_client().flush()
        except Exception:
            pass
