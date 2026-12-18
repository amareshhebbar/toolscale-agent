from __future__ import annotations

import asyncio
import base64
import time
from typing import Any

import httpx

from toolscale.retrieval.cache import Cache


class PayPalTokenManager:
    def __init__(self, client_id: str, secret: str, base_url: str, cache: Cache, client: httpx.AsyncClient | None = None):
        self.client_id = client_id or "mock-client"
        self.secret = secret or "mock-secret"
        self.base_url = base_url.rstrip("/")
        self.cache = cache
        self.client = client
        self.lock = asyncio.Lock()
        self.refreshes = 0

    @property
    def key(self) -> str:
        return f"paypal:token:{self.client_id}:{self.base_url}"

    async def token(self, force: bool = False) -> str:
        if not force:
            cached = await self.cache.get(self.key)
            if cached and cached.get("exp", 0) > time.time() + 60:
                return cached["token"]
        async with self.lock:
            if not force:
                cached = await self.cache.get(self.key)
                if cached and cached.get("exp", 0) > time.time() + 60:
                    return cached["token"]
            return await self._fetch()

    async def _fetch(self) -> str:
        basic = base64.b64encode(f"{self.client_id}:{self.secret}".encode()).decode()
        headers = {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
        client = self.client or httpx.AsyncClient(timeout=20)
        try:
            r = await client.post(f"{self.base_url}/v1/oauth2/token", headers=headers, data={"grant_type": "client_credentials"})
        finally:
            if self.client is None:
                await client.aclose()
        if r.status_code != 200:
            raise RuntimeError(f"PayPal OAuth failed {r.status_code}: {r.text[:200]}")
        data: dict[str, Any] = r.json()
        exp = time.time() + int(data.get("expires_in", 3600))
        await self.cache.set(self.key, {"token": data["access_token"], "exp": exp}, ttl=max(60, int(data.get("expires_in", 3600)) - 60))
        self.refreshes += 1
        return data["access_token"]
