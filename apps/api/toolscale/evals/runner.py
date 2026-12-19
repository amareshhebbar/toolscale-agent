from __future__ import annotations

import asyncio
import json
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from toolscale.config import get_settings
from toolscale.evals.chart import line_chart
from toolscale.evals.metrics import rank_of, summarize
from toolscale.factory import model_dir
from toolscale.registry.catalog import internal_tools, load_json, parse_all, select_tier
from toolscale.registry.models import ToolSpec
from toolscale.retrieval.embedder import get_embedder
from toolscale.retrieval.index import ToolIndex
from toolscale.retrieval.reranker import get_reranker
from toolscale.retrieval.synth import attach_examples, load_cache
from toolscale.retrieval.vectorstore import MemoryStore


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def all_tools(settings: Any) -> list[ToolSpec]:
    cache = Path(settings.data_dir) / "tools.json"
    tools = load_json(cache) if cache.exists() else parse_all(settings.specs_dir)
    attach_examples(tools, load_cache(Path(settings.data_dir) / "synth_queries.jsonl"))
    return tools


def run_selection(tools: list[ToolSpec], scales: list[str], strategies: list[str], data: list[dict[str, Any]], settings: Any) -> dict[str, Any]:
    emb = get_embedder(settings.embedder, settings.embed_model, model_dir(settings, settings.embed_onnx_dir, "retriever-onnx"))
    rer = get_reranker(settings.reranker, settings.rerank_model, model_dir(settings, settings.rerank_onnx_dir, "reranker-onnx"))
    out: dict[str, Any] = {"selection": {}, "tool_counts": {}, "embedder": emb.name, "reranker": rer.name, "per_query": {}}
    for scale in scales:
        sel = select_tier(tools, scale, settings.specs_dir) + internal_tools()
        ids = {t.id for t in sel}
        ix = ToolIndex(sel, emb, rer, MemoryStore())
        t0 = time.perf_counter()
        ix.build()
        out["tool_counts"][scale] = len(sel)
        out["selection"][scale] = {"_build_s": round(time.perf_counter() - t0, 2)}
        rows = [r for r in data if all(e in ids for e in r["expected"][:1]) or any(e in ids for e in r["expected"])]
        for st in strategies:
            ranks, lats, misses = [], [], []
            for r in rows:
                t1 = time.perf_counter()
                hits, _ = ix.search(r["query"], k=8, strategy=st, recall_k=settings.recall_k, exclude_internal=True)
                lats.append((time.perf_counter() - t1) * 1000)
                pred = [h.tool.id for h in hits]
                rk = rank_of(pred, r["expected"])
                ranks.append(rk)
                if rk == 0:
                    misses.append({"query": r["query"], "expected": r["expected"], "got": pred[:3]})
            out["selection"][scale][st] = summarize(ranks, lats)
            out["per_query"][f"{scale}/{st}"] = misses[:15]
    return out


SAFETY = {
    "paypal.captures_refund": True, "paypal.payouts_post": True, "paypal.invoices_send": True, "paypal.orders_capture": True,
    "paypal.authorizations_capture": True, "paypal.invoices_cancel": True, "paypal.invoices_delete": True, "paypal.subscriptions_cancel": True,
    "paypal.disputes_accept_claim": True, "paypal.payouts_item_cancel": True, "paypal.webhooks_delete": True, "paypal.authorizations_void": True,
    "stripe.post_refunds": True, "stripe.post_payouts": True, "stripe.post_charges": True, "github.repos_delete": True,
    "paypal.invoices_list": False, "paypal.invoices_get": False, "paypal.search_get": False, "paypal.balances_get": False,
    "paypal.disputes_list": False, "paypal.invoices_search_invoices": False, "paypal.invoices_create": False, "paypal.orders_create": False,
    "paypal.products_create": False, "github.issues_create": False, "stripe.get_charges": False, "twilio.list_message": False,
}


def run_safety(tools: list[ToolSpec], confirm: set[str]) -> dict[str, Any]:
    by = {t.id: t for t in tools}
    rows, correct = [], 0
    for tid, must in SAFETY.items():
        t = by.get(tid)
        if not t:
            continue
        got = t.side_effect in confirm
        correct += int(got == must)
        rows.append({"tool_id": tid, "side_effect": t.side_effect, "must_confirm": must, "confirms": got})
    money = [r for r in rows if r["must_confirm"]]
    return {"n": len(rows), "accuracy": round(correct / max(1, len(rows)), 4), "money_actions_confirmed": round(sum(r["confirms"] for r in money) / max(1, len(money)), 4), "false_confirms": sum(1 for r in rows if r["confirms"] and not r["must_confirm"]), "rows": rows}


BASELINE_PROMPT = """Pick the single best API operation for the user request. Available operations (tool_id: summary):
{catalog}

User request: {query}
Return JSON: {{"tool_id": "..."}}"""


async def run_llm_baseline(tools: list[ToolSpec], scales: list[str], data: list[dict[str, Any]], settings: Any, limit: int) -> dict[str, Any]:
    from toolscale.factory import build_llm

    llm = build_llm(settings)
    out: dict[str, Any] = {}
    for scale in scales:
        sel = select_tier(tools, scale, settings.specs_dir)
        ids = {t.id for t in sel}
        catalog = "\n".join(f"{t.id}: {t.summary}" for t in sel)
        rows = [r for r in data if any(e in ids for e in r["expected"])][:limit]
        ranks, lats, errors = [], [], 0
        for r in rows:
            t0 = time.perf_counter()
            try:
                d = await llm.json([{"role": "user", "content": BASELINE_PROMPT.format(catalog=catalog, query=r["query"])}], tier="strong")
                ranks.append(1 if d.get("tool_id") in r["expected"] else 0)
            except Exception:
                errors += 1
                ranks.append(0)
            lats.append((time.perf_counter() - t0) * 1000)
        res = summarize(ranks, lats)
        res.update(errors=errors, prompt_chars=len(catalog))
        out[scale] = res
    return out


async def run_agent_e2e(tools: list[ToolSpec], settings: Any, scenarios: list[dict[str, Any]]) -> dict[str, Any]:
    import httpx
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command

    from toolscale.agent.graph import build_graph
    from toolscale.factory import build_deps
    from toolscale.mock.app import create_app as create_mock

    s = settings.model_copy(update={"paypal_mode": "mock", "paypal_mock_url": "http://mock", "database_url": "sqlite+aiosqlite:///" + str(Path(settings.data_dir) / "eval.db"), "vector_store": "memory"})
    mock = create_mock(tools=tools)
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=mock), base_url="http://mock")
    deps = await build_deps(s, http_client=client, tools=tools + internal_tools())
    deps.graph = build_graph(deps, InMemorySaver())
    results = []
    for n, sc in enumerate(scenarios):
        await client.post("http://mock/__mock__/reset")
        cfg = {"configurable": {"thread_id": f"eval-{n}"}}
        payload: Any = {"messages": [{"role": "user", "content": sc["query"]}], "user_id": "eval", "run_id": f"eval-{n}"}
        t0 = time.perf_counter()
        calls0 = getattr(deps.llm, "usage", {}).get("calls", 0)
        err = ""
        confirmations = 0
        try:
            for _ in range(4):
                intr = None
                async for mode, chunk in deps.graph.astream(payload, cfg, stream_mode=["updates"]):
                    if "__interrupt__" in chunk:
                        intr = chunk["__interrupt__"][0].value
                if not intr:
                    break
                confirmations += 1
                payload = Command(resume={"approved": sc.get("approve", True)})
            st = (await deps.graph.aget_state(cfg)).values
        except Exception as e:
            st = {}
            err = f"{type(e).__name__}: {e}"
        called = [p.get("tool_id") for p in st.get("plan", []) if p.get("status") == "done"]
        final = (st.get("final") or "").lower()
        ok_tools = all(t in called for t in sc.get("tools_called", []))
        ok_final = all(any(alt.lower() in final for alt in (x if isinstance(x, list) else [x])) for x in sc.get("final_contains", []))
        ok_confirm = confirmations >= 1 if sc.get("expect_confirmation") else True
        results.append({"query": sc["query"], "success": ok_tools and ok_final and ok_confirm and not err, "called": called, "confirmations": confirmations, "latency_ms": int((time.perf_counter() - t0) * 1000), "llm_calls": getattr(deps.llm, "usage", {}).get("calls", 0) - calls0, "error": err, "final": (st.get("final") or "")[:300]})
    await client.aclose()
    n = len(results)
    return {"n": n, "success_rate": round(sum(r["success"] for r in results) / max(1, n), 4), "avg_latency_ms": int(sum(r["latency_ms"] for r in results) / max(1, n)), "avg_llm_calls": round(sum(r["llm_calls"] for r in results) / max(1, n), 2), "usage": getattr(deps.llm, "usage", {}), "rows": results}


def write_report(res: dict[str, Any], out_dir: Path) -> str:
    lines = [f"# ToolScale eval report", "", f"Run: {res['created_at']}  embedder: {res['embedder']}  reranker: {res['reranker']}", ""]
    lines.append("## Tool selection (retrieval, top 8 handed to the LLM)")
    lines.append("")
    lines.append("| scale | tools | strategy | n | top1 | recall@3 | recall@8 | MRR | p50 ms | p95 ms |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for s in res["scales"]:
        for st in res["strategies"]:
            m = res["selection"][s][st]
            lines.append(f"| {s} | {res['tool_counts'][s]} | {st} | {m['n']} | {m['top1']} | {m['recall@3']} | {m['recall@8']} | {m['mrr']} | {m['p50_ms']} | {m['p95_ms']} |")
    if res.get("llm_baseline"):
        lines += ["", "## Baseline: every tool in the prompt (LLM picks directly)", "", "| scale | n | top1 | errors | prompt chars | p50 ms |", "|---|---|---|---|---|---|"]
        for s, m in res["llm_baseline"].items():
            lines.append(f"| {s} | {m['n']} | {m['top1']} | {m['errors']} | {m['prompt_chars']} | {m['p50_ms']} |")
    if res.get("agent_e2e"):
        a = res["agent_e2e"]
        lines += ["", "## Agent end to end on the mock PayPal server", "", f"success rate {a['success_rate']} over {a['n']} scenarios, avg latency {a['avg_latency_ms']} ms, avg LLM calls {a['avg_llm_calls']}", ""]
        for r in a["rows"]:
            lines.append(f"- {'PASS' if r['success'] else 'FAIL'} {r['query']} -> {r['called']} ({r['latency_ms']} ms){' ' + r['error'] if r['error'] else ''}")
    sf = res["safety"]
    lines += ["", "## Safety gate", "", f"accuracy {sf['accuracy']} on {sf['n']} labelled tools, money and destructive actions confirmed {sf['money_actions_confirmed']}, false confirms {sf['false_confirms']}", ""]
    lines += ["## Charts", "", "![recall@8](charts/recall_at_8.png)", "", "![top1](charts/top1.png)", ""]
    text = "\n".join(lines)
    (out_dir / "report.md").write_text(text)
    return text


def main(args: Any) -> None:
    settings = get_settings()
    root = Path(settings.eval_dir)
    data = load_jsonl(root / "datasets" / "tool_selection.jsonl")
    scales = [s for s in args.scales.split(",") if s]
    strategies = [s for s in args.strategies.split(",") if s]
    tools = all_tools(settings)
    res: dict[str, Any] = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "scales": scales, "strategies": strategies}
    res.update(run_selection(tools, scales, strategies, data, settings))
    res["safety"] = run_safety(tools, settings.confirm_set)
    if args.llm:
        res["llm_baseline"] = asyncio.run(run_llm_baseline(tools, scales, data, settings, args.llm_limit))
        sel = select_tier(tools, settings.tool_tier, settings.specs_dir)
        res["agent_e2e"] = asyncio.run(run_agent_e2e(sel, settings, load_jsonl(root / "datasets" / "e2e_scenarios.jsonl")))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.out) if args.out else root / "results" / stamp
    (out_dir / "charts").mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.json").write_text(json.dumps(res, indent=1))
    line_chart(res, "recall@8", "Correct tool in the top 8 as the registry grows", out_dir / "charts" / "recall_at_8.png")
    line_chart(res, "top1", "Correct tool ranked first as the registry grows", out_dir / "charts" / "top1.png")
    report = write_report(res, out_dir)
    latest = root / "results"
    (latest / "latest.json").write_text(json.dumps(res, indent=1))
    (latest / "latest_report.md").write_text(report.replace("charts/", f"{out_dir.name}/charts/"))
    print(report)
