from __future__ import annotations

import asyncio
import base64
import os
import time
from typing import Any, Awaitable, Callable

import httpx

from toolscale.config import ROOT, Settings

SECRET_KEYS = ["GROQ_API_KEY", "AICREDITS_API_KEY", "PAYPAL_CLIENT_ID", "PAYPAL_CLIENT_SECRET", "SANDBOX_TEST_CARD", "REDIS_URL", "PINECONE_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGSMITH_API_KEY", "JWT_SECRET"]


def short(e: Exception) -> str:
    return f"{type(e).__name__}: {e}".replace("\n", " ")[:300]


async def timed(fn: Callable[[], Awaitable[str]]) -> tuple[bool, str, int]:
    t0 = time.perf_counter()
    try:
        msg = await asyncio.wait_for(fn(), timeout=30)
        return True, msg, int((time.perf_counter() - t0) * 1000)
    except Exception as e:
        return False, short(e), int((time.perf_counter() - t0) * 1000)


async def check_llm(s: Settings, model: str) -> str:
    import litellm

    from toolscale.llm.client import LiteLLM

    litellm.suppress_debug_info = True

    kw: dict[str, Any] = {"model": model, "messages": [{"role": "user", "content": "Reply with the single word OK"}], "max_tokens": 5, "timeout": 25}
    if model.startswith("ollama"):
        kw["api_base"] = s.ollama_api_base
    kw.update(LiteLLM(model, model, [], aicredits_key=s.aicredits_api_key, aicredits_base=s.aicredits_base_url).provider_kwargs(model))
    r = await litellm.acompletion(**kw)
    return (r.choices[0].message.content or "").strip()[:40]


async def check_paypal(s: Settings) -> str:
    if s.paypal_mode != "sandbox":
        return f"skipped, PAYPAL_MODE={s.paypal_mode}"
    from datetime import datetime, timedelta, timezone

    basic = base64.b64encode(f"{s.paypal_client_id}:{s.paypal_client_secret}".encode()).decode()
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=7)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    probes = [
        ("invoices", "GET", "/v2/invoicing/invoices?page_size=1"),
        ("transactions", "GET", f"/v1/reporting/transactions?start_date={start.strftime(fmt)}&end_date={end.strftime(fmt)}&page_size=1"),
        ("balances", "GET", "/v1/reporting/balances"),
        ("disputes", "GET", "/v1/customer/disputes?page_size=1"),
    ]
    async with httpx.AsyncClient(timeout=25) as c:
        r = await c.post(f"{s.paypal_base}/v1/oauth2/token", headers={"Authorization": f"Basic {basic}"}, data={"grant_type": "client_credentials"})
        if r.status_code != 200:
            raise RuntimeError(f"token HTTP {r.status_code} {r.text[:200]}")
        tok = r.json()["access_token"]
        app_id = r.json().get("app_id", "?")
        out, bad = [], []
        for name, method, path in probes:
            pr = await c.request(method, f"{s.paypal_base}{path}", headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
            out.append(f"{name} {pr.status_code}")
            if pr.status_code in (401, 403):
                bad.append(name)
    msg = f"app {app_id}, client id starts {s.paypal_client_id[:8]}: " + ", ".join(out)
    if bad:
        raise RuntimeError(msg + f". Not allowed: {', '.join(bad)}. Check the Features of the app whose Client ID starts with {s.paypal_client_id[:8]}, then wait a few minutes")
    return msg


async def check_redis(s: Settings) -> str:
    if not s.redis_url:
        return "skipped, REDIS_URL empty"
    import redis.asyncio as redis

    r = redis.from_url(s.redis_url, decode_responses=True)
    await r.ping()
    info = await r.info("memory")
    policy = (await r.config_get("maxmemory-policy")).get("maxmemory-policy", "unknown") if hasattr(r, "config_get") else "unknown"
    await r.aclose()
    return f"ping ok, used {int(info.get('used_memory', 0)) / 1048576:.2f} MB, eviction {policy}"


async def check_pinecone(s: Settings) -> str:
    if s.vector_store != "pinecone":
        return f"skipped, VECTOR_STORE={s.vector_store}"
    from pinecone import Pinecone

    names = await asyncio.to_thread(lambda: [i["name"] if isinstance(i, dict) else i.name for i in Pinecone(api_key=s.pinecone_api_key).list_indexes()])
    return "ok, indexes: " + (", ".join(names) or "none yet (created on first start)")


async def check_langfuse(s: Settings) -> str:
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return "skipped, keys empty"
    host = os.getenv("LANGFUSE_HOST") or os.getenv("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com"
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(f"{host.rstrip('/')}/api/public/projects", auth=(os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"]))
    if r.status_code != 200:
        other = "https://us.cloud.langfuse.com" if "us." not in host else "https://cloud.langfuse.com"
        raise RuntimeError(f"HTTP {r.status_code} at {host}. Check the keys, or try LANGFUSE_HOST={other}")
    data = r.json().get("data") or [{}]
    return f"ok, project {data[0].get('name', '?')} at {host}"


async def check_langsmith(s: Settings) -> str:
    key = os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY")
    if not key:
        return "skipped, key empty"
    configured = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com").rstrip("/")
    endpoints = [configured] + [e for e in ("https://api.smith.langchain.com", "https://eu.api.smith.langchain.com") if e != configured]
    ws = os.getenv("LANGSMITH_WORKSPACE_ID", "")
    results = []
    async with httpx.AsyncClient(timeout=20) as c:
        for ep in endpoints:
            for use_ws in ([True, False] if ws else [False]):
                headers = {"x-api-key": key}
                if use_ws:
                    headers["X-Tenant-Id"] = ws
                r = await c.get(f"{ep}/api/v1/sessions?limit=1", headers=headers)
                label = f"{ep}{' + workspace' if use_ws else ''}"
                if r.status_code == 200:
                    if ep == configured:
                        return f"ok at {label}, LANGSMITH_TRACING={os.getenv('LANGSMITH_TRACING') or 'not set'}"
                    raise RuntimeError(f"works at {label} but LANGSMITH_ENDPOINT is {configured}. Set LANGSMITH_ENDPOINT={ep}")
                results.append(f"{label}: {r.status_code}")
    raise RuntimeError("no endpoint accepted the key (" + "; ".join(results) + "). Create a new Personal Access Token in LangSmith Settings, API Keys")


async def run(s: Settings) -> list[dict[str, Any]]:
    env_file = ROOT / ".env"
    rows: list[dict[str, Any]] = []
    print(f".env file: {env_file} {'found' if env_file.exists() else 'NOT FOUND'}")
    print(f"PAYPAL_MODE={s.paypal_mode}  EMBED_MOCK={s.embed_mock}  VECTOR_STORE={s.vector_store}  EMBEDDER={s.embedder}")
    print(f"LLM_STRONG={s.llm_strong}  LLM_FAST={s.llm_fast}  LLM_FALLBACKS={','.join(s.fallbacks) or '(none)'}")
    print("keys set: " + ", ".join(f"{k}={'yes' if os.getenv(k) else 'NO'}" for k in SECRET_KEYS))
    print()
    models = []
    for m in [s.llm_strong, s.llm_fast, *s.fallbacks]:
        if m not in models:
            models.append(m)
    checks: list[tuple[str, Callable[[], Awaitable[str]]]] = [(f"llm {m}", (lambda m=m: check_llm(s, m))) for m in models]
    checks += [("paypal", lambda: check_paypal(s)), ("redis", lambda: check_redis(s)), ("pinecone", lambda: check_pinecone(s)), ("langfuse", lambda: check_langfuse(s)), ("langsmith", lambda: check_langsmith(s))]
    for name, fn in checks:
        ok, msg, ms = await timed(fn)
        rows.append({"check": name, "ok": ok, "detail": msg, "ms": ms})
        print(f"{'PASS' if ok else 'FAIL'}  {name:<40} {ms:>6} ms  {msg}")
    return rows
