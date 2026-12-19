from __future__ import annotations

import contextlib
import json
import logging
from pathlib import Path
from typing import Any, AsyncIterator

import httpx

from toolscale.config import Settings
from toolscale.db.repo import Repo
from toolscale.db.session import Database
from toolscale.deps import Deps
from toolscale.execution.auth import PayPalTokenManager
from toolscale.execution.executor import Executor
from toolscale.internal_tools.handlers import make_handlers
from toolscale.kb.store import KnowledgeBase, load_markdown
from toolscale.llm.client import BaseLLM, LiteLLM
from toolscale.registry.catalog import internal_tools, load_json, parse_all, save_json, select_tier
from toolscale.registry.models import ToolSpec
from toolscale.retrieval.cache import Cache
from toolscale.retrieval.embedder import get_embedder
from toolscale.retrieval.index import ToolIndex
from toolscale.retrieval.reranker import get_reranker
from toolscale.retrieval.synth import attach_examples, load_cache
from toolscale.retrieval.vectorstore import make_store

log = logging.getLogger("toolscale")


def model_dir(settings: Settings, explicit: str, name: str) -> str:
    if explicit:
        return explicit
    p = Path(settings.models_dir) / name
    return str(p) if p.exists() else ""


async def load_tools(settings: Settings, repo: Repo | None = None) -> list[ToolSpec]:
    tools: list[ToolSpec] = []
    if repo is not None:
        try:
            tools = await repo.load_tools()
        except Exception:
            tools = []
    tools = [t for t in tools if t.service != "internal"]
    cache_file = Path(settings.data_dir) / "tools.json"
    if not tools and cache_file.exists():
        tools = load_json(cache_file)
    if not tools:
        tools = parse_all(settings.specs_dir)
        save_json(tools, cache_file)
    tools = select_tier(tools, settings.tool_tier, settings.specs_dir)
    attach_examples(tools, load_cache(Path(settings.data_dir) / "synth_queries.jsonl"))
    return tools + internal_tools()


def build_llm(settings: Settings) -> BaseLLM:
    return LiteLLM(settings.llm_fast, settings.llm_strong, settings.fallbacks, settings.llm_timeout, settings.ollama_api_base, settings.aicredits_api_key, settings.aicredits_base_url)


async def build_deps(settings: Settings, llm: BaseLLM | None = None, http_client: httpx.AsyncClient | None = None, db: Database | None = None, tools: list[ToolSpec] | None = None) -> Deps:
    db = db or Database(settings.async_db_url)
    await db.init()
    repo = Repo(db)
    if tools is None:
        tools = await load_tools(settings, repo)
    embedder = get_embedder(settings.embedder, settings.embed_model, model_dir(settings, settings.embed_onnx_dir, "retriever-onnx"))
    reranker = get_reranker(settings.reranker, settings.rerank_model, model_dir(settings, settings.rerank_onnx_dir, "reranker-onnx"))
    store = make_store(settings, f"tools-{embedder.name}", embedder.dim)
    index = ToolIndex(tools, embedder, reranker, store)
    n = index.build()
    log.info("tool index ready: %d tools, embedded %d, embedder=%s reranker=%s store=%s", len(tools), n, embedder.name, reranker.name, store.name)
    chunks = load_markdown([Path(settings.kb_dir) / "seed", Path(settings.kb_dir) / "clean"])
    kb_store = make_store(settings, f"kb-{embedder.name}", embedder.dim)
    kb = KnowledgeBase(chunks, embedder, reranker, kb_store)
    kb.build()
    cache = Cache(settings.redis_url)
    tokens = PayPalTokenManager(settings.paypal_client_id, settings.paypal_client_secret, settings.paypal_base, cache, http_client)
    mock_app = None
    mock_client = None
    if settings.embed_mock:
        from toolscale.mock.app import create_app as create_mock

        mock_app = create_mock(tools=[t for t in tools if t.service != "internal"])
        mock_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=mock_app), base_url="http://mock", timeout=settings.http_timeout)
        if settings.paypal_base.startswith("http://mock") and http_client is None:
            tokens.client = mock_client
    deps = Deps(settings=settings, llm=llm or build_llm(settings), index=index, kb=kb, executor=None, repo=repo, cache=cache, mock_app=mock_app)  # type: ignore[arg-type]
    deps.executor = Executor(settings, tokens, http_client, make_handlers(deps), mock_client=mock_client)
    return deps


@contextlib.asynccontextmanager
async def checkpointer(settings: Settings) -> AsyncIterator[Any]:
    url = settings.pg_checkpoint_url
    if url:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        async with AsyncPostgresSaver.from_conn_string(url) as saver:
            await saver.setup()
            yield saver
        return
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    path = Path(settings.data_dir) / "checkpoints.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(path)) as saver:
        yield saver


def dumps(obj: Any) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)
