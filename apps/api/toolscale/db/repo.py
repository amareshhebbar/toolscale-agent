from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, desc, select

from toolscale.db.models import Confirmation, Run, Thread, ToolCall, ToolRow, User
from toolscale.db.session import Database
from toolscale.registry.models import ToolSpec


class Repo:
    def __init__(self, db: Database):
        self.db = db

    async def create_user(self, email: str, password_hash: str) -> User:
        async with self.db.session() as s:
            u = User(email=email.lower(), password_hash=password_hash)
            s.add(u)
            await s.commit()
            return u

    async def user_by_email(self, email: str) -> User | None:
        async with self.db.session() as s:
            return (await s.execute(select(User).where(User.email == email.lower()))).scalar_one_or_none()

    async def user_by_id(self, uid: str) -> User | None:
        async with self.db.session() as s:
            return await s.get(User, uid)

    async def create_thread(self, user_id: str, title: str = "New chat") -> Thread:
        async with self.db.session() as s:
            t = Thread(user_id=user_id, title=title[:255])
            s.add(t)
            await s.commit()
            return t

    async def get_thread(self, user_id: str, thread_id: str) -> Thread | None:
        async with self.db.session() as s:
            t = await s.get(Thread, thread_id)
            return t if t and t.user_id == user_id else None

    async def list_threads(self, user_id: str) -> list[Thread]:
        async with self.db.session() as s:
            q = select(Thread).where(Thread.user_id == user_id).order_by(desc(Thread.updated_at))
            return list((await s.execute(q)).scalars())

    async def touch_thread(self, thread_id: str, title: str | None = None) -> None:
        async with self.db.session() as s:
            t = await s.get(Thread, thread_id)
            if t:
                t.updated_at = datetime.now(timezone.utc)
                if title and t.title == "New chat":
                    t.title = title[:80]
                await s.commit()

    async def delete_thread(self, user_id: str, thread_id: str) -> bool:
        async with self.db.session() as s:
            t = await s.get(Thread, thread_id)
            if not t or t.user_id != user_id:
                return False
            await s.delete(t)
            await s.commit()
            return True

    async def create_run(self, user_id: str, thread_id: str, message: str) -> Run:
        async with self.db.session() as s:
            r = Run(user_id=user_id, thread_id=thread_id, message=message)
            s.add(r)
            await s.commit()
            return r

    async def update_run(self, run_id: str, **fields: Any) -> None:
        async with self.db.session() as s:
            r = await s.get(Run, run_id)
            if not r:
                return
            for k, v in fields.items():
                setattr(r, k, v)
            r.updated_at = datetime.now(timezone.utc)
            await s.commit()

    async def get_run(self, user_id: str, run_id: str) -> Run | None:
        async with self.db.session() as s:
            r = await s.get(Run, run_id)
            return r if r and r.user_id == user_id else None

    async def list_runs(self, user_id: str, limit: int = 20, thread_id: str | None = None) -> list[Run]:
        async with self.db.session() as s:
            q = select(Run).where(Run.user_id == user_id)
            if thread_id:
                q = q.where(Run.thread_id == thread_id)
            q = q.order_by(desc(Run.created_at)).limit(limit)
            return list((await s.execute(q)).scalars())

    async def add_tool_call(self, **fields: Any) -> ToolCall:
        async with self.db.session() as s:
            c = ToolCall(**fields)
            s.add(c)
            await s.commit()
            return c

    async def tool_calls(self, run_id: str) -> list[ToolCall]:
        async with self.db.session() as s:
            q = select(ToolCall).where(ToolCall.run_id == run_id).order_by(ToolCall.created_at)
            return list((await s.execute(q)).scalars())

    async def create_confirmation(self, run_id: str, user_id: str, thread_id: str, actions: list[dict[str, Any]]) -> Confirmation:
        async with self.db.session() as s:
            c = Confirmation(run_id=run_id, user_id=user_id, thread_id=thread_id, actions=actions)
            s.add(c)
            await s.commit()
            return c

    async def get_confirmation(self, user_id: str, cid: str) -> Confirmation | None:
        async with self.db.session() as s:
            c = await s.get(Confirmation, cid)
            return c if c and c.user_id == user_id else None

    async def decide_confirmation(self, cid: str, status: str) -> None:
        async with self.db.session() as s:
            c = await s.get(Confirmation, cid)
            if c:
                c.status = status
                c.decided_at = datetime.now(timezone.utc)
                await s.commit()

    async def pending_confirmations(self, user_id: str) -> list[Confirmation]:
        async with self.db.session() as s:
            q = select(Confirmation).where(Confirmation.user_id == user_id, Confirmation.status == "pending").order_by(desc(Confirmation.created_at))
            return list((await s.execute(q)).scalars())

    async def replace_tools(self, tools: list[ToolSpec]) -> None:
        async with self.db.session() as s:
            await s.execute(delete(ToolRow))
            for i in range(0, len(tools), 500):
                s.add_all(
                    ToolRow(id=t.id, service=t.service, group=t.group, side_effect=t.side_effect, summary=t.summary, spec=t.model_dump())
                    for t in tools[i : i + 500]
                )
                await s.flush()
            await s.commit()

    async def load_tools(self) -> list[ToolSpec]:
        async with self.db.session() as s:
            rows = (await s.execute(select(ToolRow))).scalars()
            return [ToolSpec(**r.spec) for r in rows]
