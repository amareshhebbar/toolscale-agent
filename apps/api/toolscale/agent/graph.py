from __future__ import annotations

import asyncio
import json
import operator
import time
from datetime import datetime, timezone
from typing import Annotated, Any, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from toolscale.agent import prompts
from toolscale.agent.validate import validate_args
from toolscale.deps import Deps
from toolscale.observability import traced
from toolscale.registry.models import ToolSpec

INTERNAL_IDS = ("internal.rag_search", "internal.system_search", "internal.compute")
OPEN = ("pending", "repair")


class AgentState(TypedDict, total=False):
    messages: Annotated[list[dict[str, Any]], operator.add]
    user_id: str
    run_id: str
    today: str
    request: str
    plan: list[dict[str, Any]]
    results: dict[str, Any]
    final: str
    loops: int


def emit(event: str, **data: Any) -> None:
    try:
        get_stream_writer()({"event": event, **data})
    except Exception:
        pass


def trunc(obj: Any, n: int = 2500) -> str:
    text = json.dumps(obj, ensure_ascii=False, default=str)
    return text if len(text) <= n else text[:n] + f"...(truncated, {len(text)} chars total)"


def history(messages: list[dict[str, Any]], n: int = 10) -> list[dict[str, str]]:
    return [{"role": m["role"], "content": str(m["content"])[:2000]} for m in messages[-n:] if m.get("role") in ("user", "assistant")]


def build_graph(deps: Deps, checkpointer: Any = None):
    s = deps.settings

    @traced("start", kind="span")
    async def start(state: AgentState) -> dict[str, Any]:
        last = next((m["content"] for m in reversed(state.get("messages", [])) if m.get("role") == "user"), "")
        return {"request": last, "plan": [], "results": {}, "final": "", "loops": 0, "today": state.get("today") or datetime.now(timezone.utc).date().isoformat()}

    @traced("plan", kind="agent")
    async def plan(state: AgentState) -> dict[str, Any]:
        cat = deps.index.catalog()
        catalog = "\n".join(f"- {svc}: {', '.join(g)}" for svc, g in cat.items() if svc != "internal")
        sys = prompts.PLAN.format(n_tools=len(deps.index.tools), services=", ".join(x for x in deps.index.services if x != "internal"), today=state["today"], catalog=catalog, max_steps=s.max_steps)
        data = await deps.llm.json([{"role": "system", "content": sys}, *history(state.get("messages", []))], tier="strong")
        if data.get("reply"):
            emit("plan", steps=[], reply=True)
            return {"final": str(data["reply"])}
        if data.get("clarify") and not data.get("steps"):
            emit("plan", steps=[], clarify=data["clarify"])
            return {"final": str(data["clarify"])}
        steps = []
        for n, st in enumerate((data.get("steps") or [])[: s.max_steps]):
            sid = str(st.get("id") or f"s{n + 1}")
            steps.append({"id": sid, "goal": str(st.get("goal", "")), "service": st.get("service"), "depends_on": [str(d) for d in st.get("depends_on") or []], "status": "pending", "attempts": 0, "error": "", "tool_id": "", "args": {}, "candidates": [], "needs_confirm": False, "confirmed": False})
        ids = {x["id"] for x in steps}
        for st in steps:
            st["depends_on"] = [d for d in st["depends_on"] if d in ids and d != st["id"]]
        if not steps:
            return {"final": "I could not work out what to do. Could you rephrase the request?"}
        emit("plan", steps=[{k: st[k] for k in ("id", "goal", "service", "depends_on")} for st in steps])
        return {"plan": steps}

    async def retrieve(goal: str, service: Any) -> tuple[list[ToolSpec], list[dict[str, Any]], dict[str, float]]:
        hint = [service] if isinstance(service, str) and service in deps.index.services else None
        cache_key = f"ret:{hint}:{deps.cache.norm_key(goal)}"
        cached = await deps.cache.get(cache_key)
        if cached:
            tools = [deps.index.tools[i] for i in cached["ids"] if i in deps.index.tools]
            return tools, cached["hits"], {"cache_hit": 1.0}
        hits, timings = deps.index.search(goal, k=s.top_k, strategy="full", services=hint, recall_k=s.recall_k, exclude_internal=True)
        tools = [h.tool for h in hits]
        hit_info = [h.as_dict() for h in hits]
        compact = [{"tool_id": h["tool_id"], "service": h["service"], "score": h["score"]} for h in hit_info]
        await deps.cache.set(cache_key, {"ids": [t.id for t in tools], "hits": compact}, ttl=s.retrieval_cache_ttl)
        return tools, hit_info, timings

    async def choose(state: AgentState, step: dict[str, Any]) -> dict[str, Any]:
        step = dict(step)
        tools, hit_info, timings = await retrieve(step["goal"], step.get("service"))
        top_score = hit_info[0]["score"] if hit_info else 0.0
        emit("retrieval", step=step["id"], goal=step["goal"], candidates=hit_info, timings={k: round(v, 2) for k, v in timings.items()})
        cands = tools + [deps.index.tools[i] for i in INTERNAL_IDS if i in deps.index.tools]
        results = state.get("results", {})
        prev_ids = step["depends_on"] or [k for k in results]
        previous = "\n".join(f"{k}: {trunc(results[k])}" for k in prev_ids if k in results) or "(none)"
        repair = ""
        if step.get("error"):
            repair = f"The previous attempt with tool {step.get('tool_id')} and args {trunc(step.get('args'), 800)} failed with: {step['error']}\nFix the arguments or choose another tool."
        searched = False
        local_errors: list[str] = []
        for _ in range(s.max_repairs + 2):
            cand_text = "\n".join(t.prompt_view() for t in cands)
            note = repair + ("\nValidation errors in your last answer: " + "; ".join(local_errors) if local_errors else "")
            msg = prompts.SELECT.format(sid=step["id"], goal=step["goal"], request=state["request"], today=state["today"], previous=previous, repair=note, candidates=cand_text)
            data = await deps.llm.json([{"role": "user", "content": msg}], tier="strong")
            if data.get("clarify") and not data.get("tool_id"):
                step["status"] = "clarify"
                step["error"] = str(data["clarify"])
                return step
            if data.get("search") and not data.get("tool_id") and not searched:
                searched = True
                more, extra, _ = await retrieve(str(data["search"]), step.get("service"))
                emit("retrieval", step=step["id"], goal=str(data["search"]), candidates=extra, retry=True)
                seen = {t.id for t in cands}
                cands = [t for t in more if t.id not in seen] + cands
                continue
            tid = str(data.get("tool_id", ""))
            tool = next((t for t in cands if t.id == tid), None)
            if tool is None:
                local_errors = [f"tool_id '{tid}' is not one of the candidates"]
                continue
            args, errors = validate_args(data.get("args") or {}, tool.params)
            if errors:
                local_errors = errors
                step["tool_id"] = tid
                emit("validation", step=step["id"], tool_id=tid, errors=errors)
                continue
            step.update(tool_id=tid, args=args, status="selected", needs_confirm=tool.side_effect in s.confirm_set, confirmed=False, candidates=[h["tool_id"] for h in hit_info], top_score=top_score)
            emit("selection", step=step["id"], tool_id=tid, args=args, side_effect=tool.side_effect, reason=str(data.get("reason", ""))[:200])
            return step
        step["status"] = "failed"
        step["error"] = "could not produce valid arguments: " + "; ".join(local_errors)
        return step

    def propagate(steps: list[dict[str, Any]]) -> None:
        by_id = {x["id"]: x for x in steps}
        changed = True
        while changed:
            changed = False
            for st in steps:
                if st["status"] in OPEN and any(by_id[d]["status"] in ("failed", "cancelled", "skipped") for d in st["depends_on"]):
                    st["status"] = "skipped"
                    st["error"] = "skipped because an earlier step did not complete"
                    changed = True

    @traced("select", kind="agent")
    async def select(state: AgentState) -> dict[str, Any]:
        steps = [dict(x) for x in state.get("plan", [])]
        by_id = {x["id"]: x for x in steps}
        propagate(steps)
        ready = [st for st in steps if st["status"] in OPEN and all(by_id[d]["status"] == "done" for d in st["depends_on"])]
        if not ready:
            return {"plan": steps, "loops": state.get("loops", 0) + 1}
        chosen = await asyncio.gather(*(choose(state, st) for st in ready))
        for c in chosen:
            by_id[c["id"]].update(c)
        propagate(steps)
        update: dict[str, Any] = {"plan": steps, "loops": state.get("loops", 0) + 1}
        clar = next((c for c in chosen if c["status"] == "clarify"), None)
        if clar:
            update["final"] = clar["error"]
        return update

    @traced("confirm", kind="span")
    async def confirm(state: AgentState) -> dict[str, Any]:
        steps = [dict(x) for x in state.get("plan", [])]
        need = [st for st in steps if st["status"] == "selected" and st["needs_confirm"] and not st["confirmed"]]
        if not need:
            return {}
        actions = []
        for st in need:
            t = deps.index.tools[st["tool_id"]]
            actions.append({"step_id": st["id"], "tool_id": t.id, "summary": t.summary, "side_effect": t.side_effect, "method": t.method, "path": t.path, "args": st["args"], "goal": st["goal"]})
        decision = interrupt({"type": "confirmation", "actions": actions})
        approved_all = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
        approved_ids = set(decision.get("step_ids") or []) if isinstance(decision, dict) and decision.get("step_ids") is not None else None
        for st in need:
            ok = approved_all and (approved_ids is None or st["id"] in approved_ids)
            if ok:
                st["confirmed"] = True
            else:
                st["status"] = "cancelled"
                st["error"] = "cancelled by user"
        emit("confirmation_result", approved=[st["id"] for st in need if st["confirmed"]], cancelled=[st["id"] for st in need if not st["confirmed"]])
        return {"plan": steps}

    async def run_step(state: AgentState, st: dict[str, Any], results: dict[str, Any]) -> tuple[dict[str, Any], Any]:
        tool = deps.index.tools[st["tool_id"]]
        attempt = st["attempts"] + 1
        res = await deps.executor.run(tool, st["args"], {"user_id": state.get("user_id", ""), "run_id": state.get("run_id", ""), "step_results": results}, idempotency_key=f"{state.get('run_id', 'r')}-{st['id']}-{attempt}")
        try:
            await deps.repo_for(state.get("user_id", "")).add_tool_call(run_id=state.get("run_id", ""), user_id=state.get("user_id", ""), step_id=st["id"], tool_id=tool.id, args=st["args"], status_code=res.status, ok=int(res.ok), result=json.loads(trunc(res.data, 20000)) if len(json.dumps(res.data, default=str)) <= 20000 else {"truncated": trunc(res.data, 20000)}, error=res.error, latency_ms=res.latency_ms, attempt=attempt)
        except Exception:
            pass
        st = dict(st)
        st["attempts"] = attempt
        emit("tool_result", step=st["id"], tool_id=tool.id, ok=res.ok, status=res.status, latency_ms=res.latency_ms, error=res.error, request=res.request, preview=trunc(res.data, 600))
        if res.ok:
            st["status"] = "done"
            st["error"] = ""
            return st, res.data
        repairable = res.status in (400, 404, 409, 422) or tool.service == "internal"
        if repairable and attempt <= s.max_repairs:
            st["status"] = "repair"
            st["error"] = res.error
            emit("repair", step=st["id"], error=res.error)
        else:
            st["status"] = "failed"
            st["error"] = res.error
        return st, None

    @traced("execute", kind="span")
    async def execute(state: AgentState) -> dict[str, Any]:
        steps = [dict(x) for x in state.get("plan", [])]
        results = dict(state.get("results", {}))
        todo = [st for st in steps if st["status"] == "selected" and (not st["needs_confirm"] or st["confirmed"])]
        internal = [st for st in todo if st["tool_id"].startswith("internal.compute")]
        external = [st for st in todo if st not in internal]
        by_id = {x["id"]: x for x in steps}
        for group in (external, internal):
            out = await asyncio.gather(*(run_step(state, st, results) for st in group))
            for st, data in out:
                by_id[st["id"]].update(st)
                if st["status"] == "done":
                    results[st["id"]] = data
        return {"plan": steps, "results": results}

    @traced("respond", kind="agent")
    async def respond(state: AgentState) -> dict[str, Any]:
        steps = state.get("plan", [])
        final = state.get("final") or ""
        if not final and steps:
            lines = []
            results = state.get("results", {})
            for st in steps:
                line = f"- {st['id']} {st['goal']} | tool={st.get('tool_id') or '-'} | status={st['status']}"
                if st.get("error"):
                    line += f" | error={st['error'][:300]}"
                if st["id"] in results:
                    line += f"\n  result: {trunc(results[st['id']], 2500)}"
                lines.append(line)
            final = await deps.llm.complete([{"role": "user", "content": prompts.RESPOND.format(request=state["request"], steps="\n".join(lines))}], tier="fast")
        if not final:
            final = "Done."
        emit("final", text=final)
        return {"final": final, "messages": [{"role": "assistant", "content": final}]}

    def after_plan(state: AgentState) -> str:
        return "respond" if state.get("final") else "select"

    def after_select(state: AgentState) -> str:
        if state.get("final"):
            return "respond"
        if any(st["status"] == "selected" for st in state.get("plan", [])):
            return "confirm"
        return "respond"

    def after_execute(state: AgentState) -> str:
        if state.get("loops", 0) >= s.max_loops:
            return "respond"
        if any(st["status"] in OPEN for st in state.get("plan", [])):
            return "select"
        return "respond"

    g = StateGraph(AgentState)
    g.add_node("start", start)
    g.add_node("plan", plan)
    g.add_node("select", select)
    g.add_node("confirm", confirm)
    g.add_node("execute", execute)
    g.add_node("respond", respond)
    g.add_edge(START, "start")
    g.add_edge("start", "plan")
    g.add_conditional_edges("plan", after_plan, {"respond": "respond", "select": "select"})
    g.add_conditional_edges("select", after_select, {"respond": "respond", "confirm": "confirm"})
    g.add_edge("confirm", "execute")
    g.add_conditional_edges("execute", after_execute, {"select": "select", "respond": "respond"})
    g.add_edge("respond", END)
    return g.compile(checkpointer=checkpointer)
