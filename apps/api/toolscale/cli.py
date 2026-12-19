from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from toolscale.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("toolscale.cli")


async def cmd_ingest(args: argparse.Namespace) -> None:
    from toolscale.db.repo import Repo
    from toolscale.db.session import Database
    from toolscale.registry.catalog import parse_all, save_json
    from toolscale.retrieval.embedder import get_embedder
    from toolscale.factory import model_dir
    from toolscale.retrieval.index import ToolIndex
    from toolscale.retrieval.reranker import Reranker
    from toolscale.retrieval.synth import attach_examples, load_cache
    from toolscale.retrieval.vectorstore import make_store
    from toolscale.registry.catalog import internal_tools, select_tier

    s = get_settings()
    tools = parse_all(s.specs_dir)
    save_json(tools, Path(s.data_dir) / "tools.json")
    db = Database(s.async_db_url)
    await db.init()
    await Repo(db).replace_tools(tools)
    await db.close()
    by = {}
    for t in tools:
        by[t.service] = by.get(t.service, 0) + 1
    log.info("parsed %d tools %s", len(tools), by)
    if args.llm_queries:
        await cmd_synth(args, tools)
    if s.vector_store != "memory":
        sel = select_tier(tools, s.tool_tier, s.specs_dir)
        attach_examples(sel, load_cache(Path(s.data_dir) / "synth_queries.jsonl"))
        sel = sel + internal_tools()
        emb = get_embedder(s.embedder, s.embed_model, model_dir(s, s.embed_onnx_dir, "retriever-onnx"))
        idx = ToolIndex(sel, emb, Reranker(), make_store(s, f"tools-{emb.name}", emb.dim))
        n = idx.build(force=True)
        log.info("upserted %d tool vectors to %s", n, s.vector_store)


async def cmd_synth(args: argparse.Namespace, tools=None) -> None:
    from toolscale.factory import build_llm
    from toolscale.registry.catalog import load_json, select_tier
    from toolscale.retrieval.synth import append_cache, llm_queries, load_cache

    s = get_settings()
    tools = tools or load_json(Path(s.data_dir) / "tools.json")
    tools = select_tier(tools, args.tier or s.tool_tier, s.specs_dir)
    path = Path(s.data_dir) / "synth_queries.jsonl"
    done = load_cache(path)
    todo = [t for t in tools if t.id not in done][: args.limit or None]
    llm = build_llm(s)
    sem = asyncio.Semaphore(args.concurrency)
    count = 0

    async def one(t):
        nonlocal count
        async with sem:
            try:
                qs = await llm_queries(llm, t, args.n)
            except Exception as e:
                log.warning("synth failed %s: %s", t.id, e)
                return
            if qs:
                append_cache(path, t.id, qs)
                count += 1
                if count % 50 == 0:
                    log.info("synth %d/%d", count, len(todo))

    await asyncio.gather(*(one(t) for t in todo))
    log.info("generated queries for %d tools into %s", count, path)


async def cmd_kb_index(args: argparse.Namespace) -> None:
    from toolscale.kb.seed import build_seed_from_specs
    from toolscale.kb.store import KnowledgeBase, load_markdown
    from toolscale.factory import model_dir
    from toolscale.retrieval.embedder import get_embedder
    from toolscale.retrieval.reranker import Reranker
    from toolscale.retrieval.vectorstore import make_store

    s = get_settings()
    n = build_seed_from_specs(s.specs_dir, Path(s.kb_dir) / "seed" / "api")
    chunks = load_markdown([Path(s.kb_dir) / "seed", Path(s.kb_dir) / "clean"])
    log.info("seed docs %d, chunks %d", n, len(chunks))
    if s.vector_store != "memory":
        emb = get_embedder(s.embedder, s.embed_model, model_dir(s, s.embed_onnx_dir, "retriever-onnx"))
        kb = KnowledgeBase(chunks, emb, Reranker(), make_store(s, f"kb-{emb.name}", emb.dim))
        log.info("upserted %d kb vectors", kb.build(force=True))


def cmd_kb_fetch(args: argparse.Namespace) -> None:
    from toolscale.kb.fetch import discover, fetch

    s = get_settings()
    urls = discover(args.limit)
    log.info("discovered %d urls", len(urls))
    n = fetch(urls, Path(s.kb_dir) / "raw", Path(s.kb_dir) / "clean", args.delay)
    log.info("saved %d cleaned docs", n)


async def cmd_seed(args: argparse.Namespace) -> None:
    from toolscale.demo.seed import seed
    from toolscale.factory import build_deps

    s = get_settings()
    deps = await build_deps(s)
    data = await seed(deps)
    await deps.executor.close()
    print(json.dumps(data, indent=1))


async def cmd_redis(args: argparse.Namespace) -> None:
    from toolscale.retrieval.cache import Cache

    s = get_settings()
    if not s.redis_url:
        print("REDIS_URL is empty")
        return
    c = Cache(s.redis_url)
    patterns = {"cache": ["ret:*"], "ratelimits": ["rl:*"], "tokens": ["paypal:token:*"], "demo": ["demo:*"], "all": ["*"]}
    if args.clear:
        for pat in patterns[args.clear]:
            print(f"cleared {await c.clear(pat)} keys matching ts:{pat}")
    if args.guard:
        print(json.dumps(await c.guard(s.redis_max_mb), indent=1))
    print(json.dumps(await c.stats(), indent=1))


async def cmd_doctor(args: argparse.Namespace) -> None:
    from toolscale.doctor import run

    rows = await run(get_settings())
    failed = [r["check"] for r in rows if not r["ok"]]
    print()
    print("all checks passed" if not failed else "failed: " + ", ".join(failed))


def cmd_serve(args: argparse.Namespace) -> None:
    import uvicorn

    uvicorn.run("toolscale.api.main:app_factory", factory=True, host=args.host, port=args.port, workers=1)


def cmd_mock(args: argparse.Namespace) -> None:
    import uvicorn

    uvicorn.run("toolscale.mock.app:app_factory", factory=True, host=args.host, port=args.port)


def cmd_eval(args: argparse.Namespace) -> None:
    from toolscale.evals.runner import main as eval_main

    eval_main(args)


async def cmd_ask(args: argparse.Namespace) -> None:
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command

    from toolscale.agent.graph import build_graph
    from toolscale.factory import build_deps

    s = get_settings()
    deps = await build_deps(s)
    deps.graph = build_graph(deps, InMemorySaver())
    config = {"configurable": {"thread_id": "cli"}}
    payload = {"messages": [{"role": "user", "content": args.message}], "user_id": "cli", "run_id": "cli"}
    while True:
        intr = None
        async for mode, chunk in deps.graph.astream(payload, config, stream_mode=["custom", "updates"]):
            if mode == "custom":
                print(json.dumps(chunk, default=str)[:600])
            elif "__interrupt__" in chunk:
                intr = chunk["__interrupt__"][0].value
        if not intr:
            break
        print("CONFIRM:", json.dumps(intr["actions"], indent=1, default=str))
        ok = args.yes or input("approve? [y/N] ").strip().lower() == "y"
        payload = Command(resume={"approved": ok})
    await deps.executor.close()


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser("toolscale")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ingest")
    a.add_argument("--llm-queries", action="store_true")
    a.add_argument("--tier", default="")
    a.add_argument("--n", type=int, default=8)
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--concurrency", type=int, default=4)
    a = sub.add_parser("synth")
    a.add_argument("--tier", default="")
    a.add_argument("--n", type=int, default=8)
    a.add_argument("--limit", type=int, default=0)
    a.add_argument("--concurrency", type=int, default=4)
    sub.add_parser("kb-index")
    sub.add_parser("seed-sandbox")
    sub.add_parser("doctor")
    a = sub.add_parser("redis")
    a.add_argument("--clear", choices=["cache", "ratelimits", "tokens", "demo", "all"])
    a.add_argument("--guard", action="store_true")
    a = sub.add_parser("kb-fetch")
    a.add_argument("--limit", type=int, default=400)
    a.add_argument("--delay", type=float, default=1.0)
    a = sub.add_parser("serve")
    a.add_argument("--host", default="0.0.0.0")
    a.add_argument("--port", type=int, default=8000)
    a = sub.add_parser("mock")
    a.add_argument("--host", default="0.0.0.0")
    a.add_argument("--port", type=int, default=8080)
    a = sub.add_parser("ask")
    a.add_argument("message")
    a.add_argument("--yes", action="store_true")
    a = sub.add_parser("eval")
    a.add_argument("--scales", default="paypal_core,paypal,t500,t2000,all")
    a.add_argument("--strategies", default="bm25,dense,hybrid,hybrid_rerank,full")
    a.add_argument("--llm", action="store_true")
    a.add_argument("--llm-limit", type=int, default=40)
    a.add_argument("--out", default="")
    args = p.parse_args(argv)
    if args.cmd == "ingest":
        asyncio.run(cmd_ingest(args))
    elif args.cmd == "synth":
        asyncio.run(cmd_synth(args))
    elif args.cmd == "kb-index":
        asyncio.run(cmd_kb_index(args))
    elif args.cmd == "doctor":
        asyncio.run(cmd_doctor(args))
    elif args.cmd == "redis":
        asyncio.run(cmd_redis(args))
    elif args.cmd == "seed-sandbox":
        asyncio.run(cmd_seed(args))
    elif args.cmd == "kb-fetch":
        cmd_kb_fetch(args)
    elif args.cmd == "serve":
        cmd_serve(args)
    elif args.cmd == "mock":
        cmd_mock(args)
    elif args.cmd == "ask":
        asyncio.run(cmd_ask(args))
    elif args.cmd == "eval":
        cmd_eval(args)


if __name__ == "__main__":
    main(sys.argv[1:])
