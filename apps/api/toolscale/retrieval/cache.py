from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from toolscale.retrieval.text import tokenize


class Cache:
    def __init__(self, redis_url: str = "", prefix: str = "ts:", max_items: int = 5000):
        self.prefix = prefix
        self.r = None
        if redis_url:
            import redis.asyncio as redis

            self.r = redis.from_url(redis_url, decode_responses=True)
        self.mem: dict[str, tuple[float, str]] = {}
        self.max_items = max_items

    @staticmethod
    def norm_key(text: str) -> str:
        return hashlib.sha1(" ".join(sorted(set(tokenize(text)))).encode()).hexdigest()

    async def get(self, key: str) -> Any:
        k = self.prefix + key
        if self.r is not None:
            try:
                v = await self.r.get(k)
                return json.loads(v) if v else None
            except Exception:
                pass
        item = self.mem.get(k)
        if not item:
            return None
        exp, v = item
        if exp and exp < time.time():
            self.mem.pop(k, None)
            return None
        return json.loads(v)

    async def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        k = self.prefix + key
        v = json.dumps(value)
        if self.r is not None:
            try:
                await self.r.set(k, v, ex=ttl)
                return
            except Exception:
                pass
        if len(self.mem) >= self.max_items:
            self.mem.pop(next(iter(self.mem)))
        self.mem[k] = (time.time() + ttl if ttl else 0, v)

    async def incr(self, key: str, ttl: int = 60) -> int:
        k = self.prefix + key
        if self.r is not None:
            try:
                n = await self.r.incr(k)
                if n == 1:
                    await self.r.expire(k, ttl)
                return int(n)
            except Exception:
                pass
        cur = await self.get(key) or 0
        await self.set(key, cur + 1, ttl)
        return cur + 1
