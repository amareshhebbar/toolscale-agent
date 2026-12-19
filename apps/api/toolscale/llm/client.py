from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any, Awaitable, Callable

import httpx

from toolscale.observability import traced

JSON_RE = re.compile(r"\{.*\}", re.S)


def parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).rstrip("`").strip()
    try:
        val = json.loads(text)
        return val if isinstance(val, dict) else {"value": val}
    except ValueError:
        m = JSON_RE.search(text)
        if m:
            return json.loads(m.group(0))
        raise


class LLMError(RuntimeError):
    pass


class BaseLLM:
    async def complete(self, messages: list[dict[str, str]], tier: str = "strong", json_mode: bool = False, temperature: float = 0.0) -> str:
        raise NotImplementedError

    async def json(self, messages: list[dict[str, str]], tier: str = "strong") -> dict[str, Any]:
        text = await self.complete(messages, tier=tier, json_mode=True)
        try:
            return parse_json(text)
        except ValueError:
            fix = messages + [{"role": "assistant", "content": text}, {"role": "user", "content": "That was not valid JSON. Reply with only the JSON object."}]
            return parse_json(await self.complete(fix, tier=tier, json_mode=True))


PROVIDERS: dict[str, tuple[str, str]] = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY"),
}


class ChatLLM(BaseLLM):
    def __init__(self, fast: str, strong: str, fallbacks: list[str], timeout: float = 60.0, ollama_base: str = "", aicredits_key: str = "", aicredits_base: str = "https://api.aicredits.in/v1", client: httpx.AsyncClient | None = None):
        self.aicredits_key = aicredits_key
        self.aicredits_base = aicredits_base
        self.models = {"fast": fast, "strong": strong}
        self.fallbacks = fallbacks
        self.timeout = timeout
        self.ollama_base = ollama_base
        self.client = client
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0, "calls": 0}

    def endpoint(self, model: str) -> tuple[str, str, str]:
        provider, _, name = model.partition("/")
        if provider == "aicredits":
            return self.aicredits_base.rstrip("/"), self.aicredits_key, name
        if provider == "ollama":
            return (self.ollama_base or "http://localhost:11434").rstrip("/") + "/v1", "ollama", name
        if provider in PROVIDERS:
            base, env = PROVIDERS[provider]
            return base, os.environ.get(env, ""), name
        return PROVIDERS["openai"][0], os.environ.get("OPENAI_API_KEY", ""), model

    def http(self) -> httpx.AsyncClient:
        if self.client is None:
            self.client = httpx.AsyncClient(timeout=self.timeout)
        return self.client

    async def call(self, model: str, messages: list[dict[str, str]], json_mode: bool, temperature: float, max_tokens: int | None = None) -> str:
        base, key, name = self.endpoint(model)
        body: dict[str, Any] = {"model": name, "messages": messages, "temperature": temperature}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if max_tokens:
            body["max_tokens"] = max_tokens
        r = await self.http().post(f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"}, timeout=self.timeout)
        if r.status_code >= 400:
            raise ProviderError(r.status_code, r.text[:300])
        data = r.json()
        u = data.get("usage") or {}
        self.usage["prompt_tokens"] += int(u.get("prompt_tokens") or 0)
        self.usage["completion_tokens"] += int(u.get("completion_tokens") or 0)
        self.usage["calls"] += 1
        return (data["choices"][0]["message"].get("content")) or ""

    @traced("llm", kind="generation")
    async def complete(self, messages: list[dict[str, str]], tier: str = "strong", json_mode: bool = False, temperature: float = 0.0) -> str:
        chain = [self.models.get(tier, self.models["strong"])] + [m for m in self.fallbacks if m != self.models.get(tier)]
        failures: list[str] = []
        for model in chain:
            use_json = json_mode
            for attempt in range(2):
                try:
                    return await self.call(model, messages, use_json, temperature)
                except ProviderError as e:
                    failures.append(f"{model}: HTTP {e.status}: {e.text[:200]}")
                    if e.status == 429 and attempt == 0:
                        await asyncio.sleep(2.0)
                        continue
                    if e.status == 400 and use_json and attempt == 0:
                        use_json = False
                        continue
                    break
                except (httpx.HTTPError, KeyError, ValueError) as e:
                    failures.append(f"{model}: {type(e).__name__}: {str(e)[:200]}")
                    break
        raise LLMError("all LLM providers failed | " + " | ".join(failures))


class ProviderError(RuntimeError):
    def __init__(self, status: int, text: str):
        super().__init__(f"HTTP {status}: {text}")
        self.status = status
        self.text = text


class FakeLLM(BaseLLM):
    def __init__(self, handler: Callable[[list[dict[str, str]], str], str | dict | Awaitable[str | dict]]):
        self.handler = handler
        self.calls: list[tuple[str, list[dict[str, str]]]] = []

    async def complete(self, messages: list[dict[str, str]], tier: str = "strong", json_mode: bool = False, temperature: float = 0.0) -> str:
        self.calls.append((tier, messages))
        out = self.handler(messages, tier)
        if asyncio.iscoroutine(out):
            out = await out
        return json.dumps(out) if isinstance(out, dict) else str(out)
