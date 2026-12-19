from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Awaitable, Callable

from toolscale.observability import traced

JSON_RE = re.compile(r"\{.*\}", re.S)
logging.getLogger("LiteLLM").setLevel(logging.WARNING)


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


class LiteLLM(BaseLLM):
    def __init__(self, fast: str, strong: str, fallbacks: list[str], timeout: float = 60.0, ollama_base: str = "", aicredits_key: str = "", aicredits_base: str = "https://api.aicredits.in/v1"):
        self.aicredits_key = aicredits_key
        self.aicredits_base = aicredits_base
        self.models = {"fast": fast, "strong": strong}
        self.fallbacks = fallbacks
        self.timeout = timeout
        self.ollama_base = ollama_base
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0, "calls": 0}

    def provider_kwargs(self, model: str) -> dict[str, Any]:
        if model.startswith("aicredits/"):
            return {"model": "openai/" + model[len("aicredits/"):], "api_base": self.aicredits_base, "api_key": self.aicredits_key}
        return {}

    @traced("llm", kind="generation")
    async def complete(self, messages: list[dict[str, str]], tier: str = "strong", json_mode: bool = False, temperature: float = 0.0) -> str:
        import litellm

        litellm.suppress_debug_info = True
        chain = [self.models.get(tier, self.models["strong"])] + [m for m in self.fallbacks if m != self.models.get(tier)]
        last: Exception | None = None
        failures: list[str] = []
        for model in chain:
            kwargs: dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature, "timeout": self.timeout}
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            if model.startswith("ollama") and self.ollama_base:
                kwargs["api_base"] = self.ollama_base
            if model.startswith("aicredits/"):
                kwargs.update(self.provider_kwargs(model))
            for attempt in range(2):
                try:
                    r = await litellm.acompletion(**kwargs)
                    u = getattr(r, "usage", None)
                    if u:
                        self.usage["prompt_tokens"] += int(getattr(u, "prompt_tokens", 0) or 0)
                        self.usage["completion_tokens"] += int(getattr(u, "completion_tokens", 0) or 0)
                    self.usage["calls"] += 1
                    return r.choices[0].message.content or ""
                except Exception as e:
                    last = e
                    failures.append(f"{model}: {type(e).__name__}: {str(e)[:200]}")
                    name = type(e).__name__
                    if "RateLimit" in name and attempt == 0:
                        await asyncio.sleep(2.0)
                        continue
                    if "BadRequest" in name and json_mode and attempt == 0:
                        kwargs.pop("response_format", None)
                        continue
                    break
        raise LLMError("all LLM providers failed | " + " | ".join(failures or [str(last)]))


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
