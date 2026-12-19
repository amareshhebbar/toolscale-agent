from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from toolscale.retrieval.text import tokenize


class Cache:
    def __init__(self, redis_url: str = "", prefix: str = "ts:", max_items: int = 5000, client: Any = None):
        self.prefix = prefix
        self.r = client
        if client is None and redis_url:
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
                await self.r.set(k, v, ex=ttl or None)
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

    async def used_mb(self) -> float:
        if self.r is None:
            return round(sum(len(k) + len(v[1]) for k, v in self.mem.items()) / 1048576, 3)
        try:
            info = await self.r.info("memory")
            return round(int(info.get("used_memory", 0)) / 1048576, 3)
        except Exception:
            return 0.0

    async def count(self, pattern: str = "*") -> int:
        if self.r is None:
            import fnmatch

            return sum(1 for k in self.mem if fnmatch.fnmatch(k, self.prefix + pattern))
        n = 0
        async for _ in self.r.scan_iter(match=self.prefix + pattern, count=500):
            n += 1
        return n

    async def clear(self, pattern: str) -> int:
        if self.r is None:
            import fnmatch

            keys = [k for k in self.mem if fnmatch.fnmatch(k, self.prefix + pattern)]
            for k in keys:
                self.mem.pop(k, None)
            return len(keys)
        n = 0
        batch: list[str] = []
        async for k in self.r.scan_iter(match=self.prefix + pattern, count=500):
            batch.append(k)
            if len(batch) >= 500:
                n += await self._unlink(batch)
                batch = []
        if batch:
            n += await self._unlink(batch)
        return n

    async def _unlink(self, keys: list[str]) -> int:
        try:
            return int(await self.r.unlink(*keys))
        except Exception:
            return int(await self.r.delete(*keys))

    async def stats(self) -> dict[str, Any]:
        groups = {"retrieval_cache": "ret:*", "rate_limits": "rl:*", "paypal_tokens": "paypal:token:*", "demo_data": "demo:*"}
        out: dict[str, Any] = {"backend": "redis" if self.r is not None else "memory", "used_mb": await self.used_mb()}
        for name, pat in groups.items():
            out[name] = await self.count(pat)
        out["total_keys"] = await self.count("*")
        return out

    async def guard(self, max_mb: float) -> dict[str, Any]:
        before = await self.used_mb()
        cleared: dict[str, int] = {}
        if before > max_mb:
            cleared["retrieval_cache"] = await self.clear("ret:*")
            if await self.used_mb() > max_mb:
                cleared["rate_limits"] = await self.clear("rl:*")
        return {"used_mb_before": before, "used_mb_after": await self.used_mb() if cleared else before, "max_mb": max_mb, "cleared": cleared}
