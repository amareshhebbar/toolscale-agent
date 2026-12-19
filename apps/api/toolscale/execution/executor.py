from __future__ import annotations

import asyncio
import base64
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable
from urllib.parse import quote

import httpx

from toolscale.execution.auth import PayPalTokenManager
from toolscale.execution.breaker import CircuitBreaker
from toolscale.observability import traced
from toolscale.registry.models import ToolSpec

RETRY_STATUS = {429, 500, 502, 503, 504}


@dataclass
class ExecResult:
    ok: bool
    status: int
    data: Any = None
    error: str = ""
    latency_ms: int = 0
    attempts: int = 1
    request: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "status": self.status, "data": self.data, "error": self.error, "latency_ms": self.latency_ms, "attempts": self.attempts, "request": self.request}


def format_error(status: int, body: Any) -> str:
    if isinstance(body, dict):
        name = body.get("name") or body.get("error") or body.get("code") or ""
        msg = body.get("message") or body.get("error_description") or ""
        if isinstance(body.get("error"), dict):
            name = body["error"].get("type", name) if isinstance(body["error"].get("type"), str) else str(name)
            msg = body["error"].get("message", msg)
        details = body.get("details") or []
        parts = []
        for d in details[:5] if isinstance(details, list) else []:
            if isinstance(d, dict):
                parts.append(" ".join(str(d.get(k, "")) for k in ("field", "issue", "description") if d.get(k)))
        out = f"HTTP {status} {name}: {msg}".strip()
        if parts:
            out += " | " + " ; ".join(parts)
        return out
    return f"HTTP {status}: {str(body)[:300]}"


InternalHandler = Callable[[ToolSpec, dict[str, Any], dict[str, Any]], Awaitable[Any]]


class Executor:
    def __init__(self, settings: Any, tokens: PayPalTokenManager | None, client: httpx.AsyncClient | None = None, internal: dict[str, InternalHandler] | None = None, mock_client: httpx.AsyncClient | None = None):
        self.s = settings
        self.tokens = tokens
        self.mock_client = mock_client
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout, limits=httpx.Limits(max_connections=100, max_keepalive_connections=20))
        self.internal = internal or {}
        self.breaker = CircuitBreaker(settings.breaker_threshold, settings.breaker_cooldown)

    async def close(self) -> None:
        await self.client.aclose()
        if self.mock_client is not None:
            await self.mock_client.aclose()

    def client_for(self, url: str) -> httpx.AsyncClient:
        if self.mock_client is not None and url.startswith("http://mock/"):
            return self.mock_client
        return self.client

    def base_url(self, tool: ToolSpec) -> str:
        override = self.s.base_url_map.get(tool.service)
        if tool.service == "paypal":
            return self.s.paypal_base
        if override:
            return override.rstrip("/")
        return tool.base_url.rstrip("/")

    def build_request(self, tool: ToolSpec, args: dict[str, Any], idem: str) -> dict[str, Any]:
        path_args = args.get("path") or {}
        url_path = tool.path
        for k, v in path_args.items():
            url_path = url_path.replace("{" + k + "}", quote(str(v), safe=""))
        query = {k: (",".join(map(str, v)) if isinstance(v, list) else v) for k, v in (args.get("query") or {}).items() if v is not None}
        body = args.get("body")
        if isinstance(body, dict) and "_raw" in body and len(body) == 1:
            body = body["_raw"]
        headers = {"Accept": "application/json"}
        if tool.method in ("POST", "PUT", "PATCH") and tool.service == "paypal":
            headers["PayPal-Request-Id"] = idem
            headers["Prefer"] = "return=representation"
        return {"method": tool.method, "url": self.base_url(tool) + url_path, "params": query, "body": body, "headers": headers}

    async def auth_headers(self, tool: ToolSpec, force: bool = False) -> dict[str, str]:
        if tool.auth == "paypal_oauth" and self.tokens:
            return {"Authorization": f"Bearer {await self.tokens.token(force)}"}
        token = self.s.token_map.get(tool.service)
        if not token:
            return {}
        if tool.auth == "basic":
            return {"Authorization": "Basic " + base64.b64encode(token.encode()).decode()}
        return {"Authorization": f"Bearer {token}"}

    @traced("tool_call", kind="tool")
    async def run(self, tool: ToolSpec, args: dict[str, Any], ctx: dict[str, Any] | None = None, idempotency_key: str | None = None) -> ExecResult:
        ctx = ctx or {}
        t0 = time.perf_counter()
        if tool.service == "internal":
            handler = self.internal.get(tool.name)
            if not handler:
                return ExecResult(False, 404, error=f"no internal handler {tool.name}")
            try:
                data = await handler(tool, args, ctx)
                return ExecResult(True, 200, data=data, latency_ms=int((time.perf_counter() - t0) * 1000), request={"internal": tool.name, "args": args})
            except Exception as e:
                return ExecResult(False, 400, error=f"{type(e).__name__}: {e}", latency_ms=int((time.perf_counter() - t0) * 1000))
        key = tool.service
        if not self.breaker.allow(key):
            return ExecResult(False, 503, error=f"circuit open for {key}, retry in {int(self.s.breaker_cooldown)}s")
        idem = idempotency_key or uuid.uuid4().hex
        req = self.build_request(tool, args, idem)
        safe_retry = tool.method in ("GET", "HEAD") or "PayPal-Request-Id" in req["headers"]
        attempts = 0
        refreshed = False
        res: ExecResult | None = None
        while True:
            attempts += 1
            try:
                headers = {**req["headers"], **(await self.auth_headers(tool, force=refreshed))}
                kwargs: dict[str, Any] = {"params": req["params"], "headers": headers}
                if req["body"] is not None and tool.method != "GET":
                    if tool.body_type == "form":
                        kwargs["data"] = {k: v for k, v in req["body"].items()} if isinstance(req["body"], dict) else req["body"]
                    else:
                        kwargs["json"] = req["body"]
                r = await self.client_for(req["url"]).request(req["method"], req["url"], **kwargs)
                try:
                    data = r.json() if r.content else {}
                except ValueError:
                    data = {"text": r.text[:2000]}
                if r.status_code == 401 and not refreshed and tool.auth == "paypal_oauth":
                    refreshed = True
                    continue
                if r.status_code in RETRY_STATUS and safe_retry and attempts <= self.s.http_retries:
                    ra = r.headers.get("retry-after")
                    await asyncio.sleep(float(ra) if ra and ra.isdigit() and float(ra) < 5 else (0.25 * 2 ** (attempts - 1)) + random.random() * 0.1)
                    continue
                ok = 200 <= r.status_code < 300
                res = ExecResult(ok, r.status_code, data=data, error="" if ok else format_error(r.status_code, data))
                break
            except (httpx.TimeoutException, httpx.TransportError) as e:
                if safe_retry and attempts <= self.s.http_retries:
                    await asyncio.sleep(0.25 * 2 ** (attempts - 1))
                    continue
                res = ExecResult(False, 0, error=f"{type(e).__name__}: {e}")
                break
            except RuntimeError as e:
                res = ExecResult(False, 0, error=str(e))
                break
        if res.ok or 400 <= res.status < 500:
            self.breaker.success(key)
        else:
            self.breaker.failure(key)
        res.latency_ms = int((time.perf_counter() - t0) * 1000)
        res.attempts = attempts
        res.request = {"method": req["method"], "url": req["url"], "params": req["params"], "body": req["body"]}
        return res
