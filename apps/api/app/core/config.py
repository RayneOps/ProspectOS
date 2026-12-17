from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration. Every value is environment-driven.

    No model id, provider URL, or secret is hardcoded in business logic. The
    defaults below are safe development defaults and are documented in
    `.env.example`.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_env: str = "development"
    app_name: str = "ProspectOS"
    app_version: str = "0.1.0"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_v1_prefix: str = "/api/v1"
    web_origin: str = "http://localhost:3000"
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    log_json: bool = True
    request_id_header: str = "X-Request-ID"
    max_request_body_bytes: int = 2 * 1024 * 1024

    # Auth / crypto
    secret_key: str = "development-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    password_min_length: int = 10
    refresh_cookie_name: str = "prospectos_refresh"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    app_encryption_key: str = ""
    auth_debug_return_reset_token: bool = False

    # Database
    database_url: str = "postgresql+psycopg://prospectos:prospectos@127.0.0.1:5434/prospectos"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_echo: bool = False
    database_statement_timeout_ms: int = 30000

    # Redis / Celery
    redis_url: str = "redis://127.0.0.1:6380/0"
    celery_broker_url: str = "redis://127.0.0.1:6380/1"
    celery_result_backend: str = "redis://127.0.0.1:6380/2"
    celery_task_always_eager: bool = False
    celery_task_time_limit: int = 900
    celery_task_soft_time_limit: int = 840
    celery_worker_concurrency: int = 4
    celery_queues: str = (
        "default,research,prospecting,enrichment,verification,ai,campaigns,replies,analytics"
    )

    # AI
    ai_default_provider: str = "nvidia"
    ai_request_timeout: int = 60
    ai_max_retries: int = 3
    ai_retry_backoff_seconds: float = 1.5
    ai_execution_mode: str = "celery"
    ai_agent_max_steps: int = 8
    ai_agent_max_tokens: int = 20000
    ai_agent_daily_run_limit: int = 200
    ai_prompt_token_budget: int = 120000
    ai_log_prompts: bool = False
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_rerank_base_url: str = "https://ai.api.nvidia.com/v1"
    nvidia_rerank_api_style: str = "catalog"
    nvidia_rerank_path_template: str = "/retrieval/{model_slug}/reranking"
    nvidia_chat_model: str = "meta/llama-3.3-70b-instruct"
    nvidia_embedding_model: str = "nvidia/llama-3.2-nv-embedqa-1b-v2"
    nvidia_rerank_model: str = "nvidia/llama-3.2-nv-rerankqa-1b-v2"
    ai_model_default: str = "meta/llama-3.3-70b-instruct"
    ai_model_fast: str = "meta/llama-3.1-8b-instruct"
    ai_model_reasoning: str = "nvidia/llama-3.3-nemotron-super-49b-v1.5"
    ai_model_research: str = "nvidia/llama-3.3-nemotron-super-49b-v1.5"
    ai_model_writing: str = "meta/llama-3.3-70b-instruct"
    ai_model_classify: str = "meta/llama-3.1-8b-instruct"
    ai_model_embedding: str = "nvidia/llama-3.2-nv-embedqa-1b-v2"
    ai_model_rerank: str = "nvidia/llama-3.2-nv-rerankqa-1b-v2"
    ai_model_capabilities_json: str = "{}"
    ai_model_pricing_json: str = "{}"
    # Extra JSON fields sent with every chat request, e.g. {"chat_template_kwargs": {"enable_thinking": false}}.
    ai_chat_extra_body_json: str = "{}"

    # Website fetching / SSRF
    website_fetch_timeout: int = 20
    website_fetch_max_bytes: int = 2 * 1024 * 1024
    website_fetch_max_redirects: int = 3
    allow_private_network_fetch: bool = False
    respect_robots_txt: bool = True
    robots_cache_seconds: int = 3600
    fetch_user_agent: str = "ProspectOSBot/0.1 (+https://prospect.rayneops.dev)"
    # Knowledge directory limits, per workspace.
    knowledge_max_items: int = 50
    # Beta gate and spend caps. New accounts wait for approval before costly research or AI actions.
    beta_require_approval: bool = True
    quota_account_runs_per_day: int = 15
    quota_global_runs_per_day: int = 150
    knowledge_max_chars: int = 100_000

    # Data providers
    data_provider_timeout: int = 30
    hunter_api_key: str = ""
    # Brave Search is a candidate provider only. It needs a payment card to activate, so it stays unset until approved.
    brave_search_api_key: str = ""
    discovery_max_pages_per_run: int = 10
    discovery_csv_max_rows: int = 500
    discovery_max_candidates: int = 5000
    discovery_csv_max_bytes: int = 500_000
    companies_house_api_key: str = ""

    # Outreach safety
    outreach_live_sending: bool = False
    outreach_daily_send_limit: int = 50
    outreach_send_interval_seconds: int = 30
    outreach_webhook_secret: str = ""
    inbound_email_webhook_secret: str = ""
    resend_api_key: str = ""
    mail_from: str = ""

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10

    @field_validator("app_env")
    @classmethod
    def _normalise_env(cls, value: str) -> str:
        return value.strip().lower()

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def celery_queue_list(self) -> list[str]:
        return [queue.strip() for queue in self.celery_queues.split(",") if queue.strip()]

    def model_for_profile(self, profile: str | None) -> str:
        mapping = {
            "default": self.ai_model_default or self.nvidia_chat_model,
            "fast": self.ai_model_fast or self.nvidia_chat_model,
            "reasoning": self.ai_model_reasoning or self.nvidia_chat_model,
            "research": self.ai_model_research or self.nvidia_chat_model,
            "writing": self.ai_model_writing or self.nvidia_chat_model,
            "classify": self.ai_model_classify or self.nvidia_chat_model,
            "embedding": self.ai_model_embedding or self.nvidia_embedding_model,
            "rerank": self.ai_model_rerank or self.nvidia_rerank_model,
        }
        return mapping.get(profile or "default", self.ai_model_default or self.nvidia_chat_model)

    @property
    def model_capability_overrides(self) -> dict[str, Any]:
        try:
            parsed = json.loads(self.ai_model_capabilities_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    @property
    def chat_extra_body(self) -> dict[str, Any]:
        try:
            parsed = json.loads(self.ai_chat_extra_body_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    @property
    def model_pricing(self) -> dict[str, Any]:
        try:
            parsed = json.loads(self.ai_model_pricing_json or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}

    def validate_runtime_secrets(self) -> list[str]:
        """Return configuration problems that must block production startup."""
        problems: list[str] = []
        if self.is_production:
            if not self.secret_key or self.secret_key.startswith("CHANGE_ME"):
                problems.append("SECRET_KEY must be set to a strong random value in production")
            if not self.app_encryption_key or self.app_encryption_key.startswith("CHANGE_ME"):
                problems.append("APP_ENCRYPTION_KEY must be set in production")
            if not self.cookie_secure:
                problems.append("COOKIE_SECURE must be true in production")
            if "localhost" in self.cors_origins or "127.0.0.1" in self.cors_origins:
                problems.append("CORS_ORIGINS must not contain localhost in production")
        return problems


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
