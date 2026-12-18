from __future__ import annotations

import contextlib
import logging
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from toolscale.agent.graph import build_graph
from toolscale.api.routes import router
from toolscale.config import Settings, get_settings
from toolscale.factory import build_deps, checkpointer
from toolscale.llm.client import BaseLLM

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app(settings: Settings | None = None, llm: BaseLLM | None = None, http_client: httpx.AsyncClient | None = None, saver: Any = None) -> FastAPI:
    settings = settings or get_settings()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        deps = await build_deps(settings, llm=llm, http_client=http_client)
        app.state.deps = deps
        if saver is not None:
            deps.graph = build_graph(deps, saver)
            yield
        else:
            async with checkpointer(settings) as cp:
                deps.graph = build_graph(deps, cp)
                yield
        await deps.executor.close()
        await deps.repo.db.close()

    app = FastAPI(title="ToolScale Agent API", version="1.0.0", lifespan=lifespan)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins or ["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
    app.include_router(router)
    return app


def app_factory() -> FastAPI:
    return create_app()
