from __future__ import annotations

from collections import OrderedDict
from types import SimpleNamespace
from typing import Any

from toolscale.db.models import new_id, now


class MemoryRepo:
    def __init__(self, max_runs: int = 2000):
        self.threads: OrderedDict[str, SimpleNamespace] = OrderedDict()
        self.runs: OrderedDict[str, SimpleNamespace] = OrderedDict()
        self.calls: dict[str, list[SimpleNamespace]] = {}
        self.confirmations: OrderedDict[str, SimpleNamespace] = OrderedDict()
        self.max_runs = max_runs

    async def user_by_id(self, uid: str) -> SimpleNamespace | None:
        return SimpleNamespace(id=uid, email="guest") if uid.startswith("guest:") else None

    async def create_thread(self, user_id: str, title: str = "New chat") -> SimpleNamespace:
        t = SimpleNamespace(id=new_id(), user_id=user_id, title=title[:255], created_at=now(), updated_at=now())
        self.threads[t.id] = t
        self._trim(self.threads)
        return t

    async def get_thread(self, user_id: str, thread_id: str) -> SimpleNamespace | None:
        t = self.threads.get(thread_id)
        return t if t and t.user_id == user_id else None

    async def list_threads(self, user_id: str) -> list[SimpleNamespace]:
        return sorted((t for t in self.threads.values() if t.user_id == user_id), key=lambda t: t.updated_at, reverse=True)

    async def touch_thread(self, thread_id: str, title: str | None = None) -> None:
        t = self.threads.get(thread_id)
        if t:
            t.updated_at = now()
            if title and t.title == "New chat":
                t.title = title[:80]

    async def delete_thread(self, user_id: str, thread_id: str) -> bool:
        t = self.threads.get(thread_id)
        if not t or t.user_id != user_id:
            return False
        del self.threads[thread_id]
        return True

    async def create_run(self, user_id: str, thread_id: str, message: str) -> SimpleNamespace:
        r = SimpleNamespace(id=new_id(), user_id=user_id, thread_id=thread_id, message=message, status="running", answer="", error="", plan=[], trace_id="", latency_ms=0, created_at=now(), updated_at=now())
        self.runs[r.id] = r
        while len(self.runs) > self.max_runs:
            old, _ = self.runs.popitem(last=False)
            self.calls.pop(old, None)
        return r

    async def update_run(self, run_id: str, **fields: Any) -> None:
        r = self.runs.get(run_id)
        if r:
            for k, v in fields.items():
                setattr(r, k, v)
            r.updated_at = now()

    async def get_run(self, user_id: str, run_id: str) -> SimpleNamespace | None:
        r = self.runs.get(run_id)
        return r if r and r.user_id == user_id else None

    async def list_runs(self, user_id: str, limit: int = 20, thread_id: str | None = None) -> list[SimpleNamespace]:
        rows = [r for r in self.runs.values() if r.user_id == user_id and (not thread_id or r.thread_id == thread_id)]
        return sorted(rows, key=lambda r: r.created_at, reverse=True)[:limit]

    async def add_tool_call(self, **fields: Any) -> SimpleNamespace:
        c = SimpleNamespace(id=new_id(), created_at=now(), **fields)
        self.calls.setdefault(fields.get("run_id", ""), []).append(c)
        return c

    async def tool_calls(self, run_id: str) -> list[SimpleNamespace]:
        return list(self.calls.get(run_id, []))

    async def create_confirmation(self, run_id: str, user_id: str, thread_id: str, actions: list[dict[str, Any]]) -> SimpleNamespace:
        c = SimpleNamespace(id=new_id(), run_id=run_id, user_id=user_id, thread_id=thread_id, actions=actions, status="pending", created_at=now(), decided_at=None)
        self.confirmations[c.id] = c
        self._trim(self.confirmations)
        return c

    async def get_confirmation(self, user_id: str, cid: str) -> SimpleNamespace | None:
        c = self.confirmations.get(cid)
        return c if c and c.user_id == user_id else None

    async def decide_confirmation(self, cid: str, status: str) -> None:
        c = self.confirmations.get(cid)
        if c:
            c.status = status
            c.decided_at = now()

    async def pending_confirmations(self, user_id: str) -> list[SimpleNamespace]:
        return sorted((c for c in self.confirmations.values() if c.user_id == user_id and c.status == "pending"), key=lambda c: c.created_at, reverse=True)

    def _trim(self, d: OrderedDict) -> None:
        while len(d) > self.max_runs:
            d.popitem(last=False)
