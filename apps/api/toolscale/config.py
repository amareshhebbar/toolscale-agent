from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(str(ROOT / ".env"), ".env"), extra="ignore")

    app_env: str = "dev"
    database_url: str = f"sqlite+aiosqlite:///{ROOT / 'data' / 'toolscale.db'}"
    checkpoint_url: str = ""
    redis_url: str = ""
    redis_max_mb: float = 24.0
    redis_guard_interval: int = 300
    retrieval_cache_ttl: int = 1800
    jwt_secret: str = "dev-secret-change-me-to-a-long-random-string"
    jwt_ttl_minutes: int = 1440
    cors_origins: str = "*"
    rate_limit_per_minute: int = 30

    specs_dir: str = str(ROOT / "specs")
    data_dir: str = str(ROOT / "data")
    kb_dir: str = str(ROOT / "kb")
    eval_dir: str = str(ROOT / "eval")
    models_dir: str = str(ROOT / "models")
    tool_tier: str = "all"

    embedder: str = "auto"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    embed_onnx_dir: str = ""
    reranker: str = "auto"
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    rerank_onnx_dir: str = ""
    vector_store: str = "memory"
    chroma_host: str = ""
    chroma_port: int = 8000
    chroma_path: str = ""
    pinecone_api_key: str = ""
    pinecone_index: str = "toolscale"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"

    top_k: int = 8
    recall_k: int = 50
    min_retrieval_score: float = 0.0

    llm_fast: str = "groq/llama-3.1-8b-instant"
    llm_strong: str = "groq/llama-3.3-70b-versatile"
    llm_fallbacks: str = "ollama/qwen2.5:7b-instruct"
    llm_timeout: float = 60.0
    aicredits_api_key: str = ""
    aicredits_base_url: str = "https://api.aicredits.in/v1"
    ollama_api_base: str = "http://localhost:11434"

    paypal_mode: str = "mock"
    paypal_client_id: str = ""
    paypal_client_secret: str = ""
    paypal_sandbox_url: str = "https://api-m.sandbox.paypal.com"
    paypal_mock_url: str = ""
    service_base_urls: str = ""
    mock_base_url: str = ""
    embed_mock: bool = False
    seed_on_start: bool = True
    sandbox_test_card: str = ""
    sandbox_card_expiry: str = "2030-12"
    public_traces: bool = True
    guest_enabled: bool = True
    service_tokens: str = ""

    confirm_levels: str = "money,destructive"
    max_steps: int = 6
    max_repairs: int = 2
    max_loops: int = 12
    http_timeout: float = 20.0
    http_retries: int = 2
    breaker_threshold: int = 5
    breaker_cooldown: float = 30.0

    @property
    def fallbacks(self) -> list[str]:
        return [m.strip() for m in self.llm_fallbacks.split(",") if m.strip()]

    @property
    def confirm_set(self) -> set[str]:
        return {x.strip() for x in self.confirm_levels.split(",") if x.strip()}

    @property
    def base_url_map(self) -> dict[str, str]:
        if self.service_base_urls:
            return {k: with_scheme(v) for k, v in json.loads(self.service_base_urls).items()}
        if self.mock_base_url or self.embed_mock:
            base = with_scheme(self.mock_base_url).rstrip("/") if self.mock_base_url else "http://mock"
            return {s: f"{base}/svc/{s}" for s in ("stripe", "github", "slack", "twilio")}
        return {}

    @property
    def paypal_base(self) -> str:
        if self.paypal_mode == "sandbox":
            return with_scheme(self.paypal_sandbox_url).rstrip("/")
        if self.embed_mock and not self.paypal_mock_url:
            return "http://mock"
        return with_scheme(self.paypal_mock_url or self.mock_base_url).rstrip("/")

    @property
    def token_map(self) -> dict[str, str]:
        return json.loads(self.service_tokens) if self.service_tokens else {}

    @property
    def async_db_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://"):]
        return url

    @property
    def pg_checkpoint_url(self) -> str:
        url = self.checkpoint_url or ""
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        return url.replace("postgresql+asyncpg://", "postgresql://")


def with_scheme(url: str) -> str:
    if url and not url.startswith(("http://", "https://")):
        return "http://" + url
    return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
