from __future__ import annotations

import contextlib
import logging
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import asyncio

from langgraph.checkpoint.memory import InMemorySaver

from toolscale.agent.graph import build_graph
from toolscale.demo.seed import ensure_seed
from toolscale.api.routes import router
from toolscale.config import Settings, get_settings
from toolscale.factory import build_deps, checkpointer
from toolscale.llm.client import BaseLLM

async def redis_guard(deps) -> None:
    log = logging.getLogger("toolscale.redis")
    while True:
        try:
            r = await deps.cache.guard(deps.settings.redis_max_mb)
            if r["cleared"]:
                log.warning("redis over %.1f MB, cleared %s, now %.2f MB", r["max_mb"], r["cleared"], r["used_mb_after"])
        except Exception as e:
            log.warning("redis guard failed: %s", e)
        await asyncio.sleep(max(30, deps.settings.redis_guard_interval))


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app(settings: Settings | None = None, llm: BaseLLM | None = None, http_client: httpx.AsyncClient | None = None, saver: Any = None) -> FastAPI:
    settings = settings or get_settings()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        deps = await build_deps(settings, llm=llm, http_client=http_client)
        app.state.deps = deps
        deps.guest_graph = build_graph(deps, InMemorySaver())
        seeding = asyncio.create_task(ensure_seed(deps)) if settings.seed_on_start else None
        guard = asyncio.create_task(redis_guard(deps)) if settings.redis_url else None
        if saver is not None:
            deps.graph = build_graph(deps, saver)
            yield
        else:
            async with checkpointer(settings) as cp:
                deps.graph = build_graph(deps, cp)
                yield
        if seeding and not seeding.done():
            seeding.cancel()
        if guard:
            guard.cancel()
        await deps.executor.close()
        await deps.repo.db.close()

    app = FastAPI(title="ToolScale Agent API", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins or ["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)

    async def mock_proxy(scope, receive, send):
        deps = getattr(app.state, "deps", None)
        if deps is None or deps.mock_app is None:
            from starlette.responses import JSONResponse

            await JSONResponse({"error": "embedded mock is off, set EMBED_MOCK=1"}, status_code=404)(scope, receive, send)
            return
        await deps.mock_app(scope, receive, send)

    app.mount("/mock", mock_proxy)
    return app


def app_factory() -> FastAPI:
    return create_app()
