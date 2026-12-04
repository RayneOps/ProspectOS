from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import ProviderError, ProviderNotConfiguredError

logger = logging.generate_logger("prospectos.ai") if hasattr(logging, "generate_logger") else logging.getLogger("prospectos.ai")


class NVIDIAProvider:
    """NVIDIA NIM integration supporting chat completions, embeddings, and reranking.

    All model identifiers and endpoints are driven from `settings`.
    """

    def __init__(self) -> None:
        self.api_key = settings.nvidia_api_key
        self.base_url = settings.nvidia_base_url.rstrip("/")
        self.rerank_base_url = settings.nvidia_rerank_base_url.rstrip("/")

    def _ensure_configured(self) -> None:
        if not self.api_key:
            raise ProviderNotConfiguredError(
                "NVIDIA_API_KEY is not configured; AI features are unavailable",
                code="provider_not_configured",
                details={"provider": "nvidia"},
            )

    def chat_completion(
        self,
        *,
        messages: list[dict[str, str]],
        profile: str = "default",
        temperature: float = 0.2,
        max_tokens: int | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._ensure_configured()
        model = settings.model_for_profile(profile)
        url = f"{self.base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if response_format:
            payload["response_format"] = response_format

        try:
            with httpx.Client(timeout=settings.ai_request_timeout) as client:
                resp = client.post(url, json=payload, headers=headers)
                if resp.status_code != 200:
                    raise ProviderError(
                        f"NVIDIA chat API returned status {resp.status_code}: {resp.text}",
                        code="nvidia_chat_error",
                        details={"status_code": resp.status_code, "response": resp.text},
                    )
                return resp.json()
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"NVIDIA chat request failed: {exc}",
                code="nvidia_http_error",
                details={"error": str(exc)},
            ) from exc

    def create_embeddings(self, texts: list[str], profile: str = "embedding") -> list[list[float]]:
        self._ensure_configured()
        model = settings.model_for_profile(profile)
        url = f"{self.base_url}/embeddings"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "input": texts,
        }

        try:
            with httpx.Client(timeout=settings.ai_request_timeout) as client:
                resp = client.post(url, json=payload, headers=headers)
                if resp.status_code != 200:
                    raise ProviderError(
                        f"NVIDIA embeddings API returned status {resp.status_code}: {resp.text}",
                        code="nvidia_embedding_error",
                    )
                data = resp.json()
                return [item["embedding"] for item in data.get("data", [])]
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"NVIDIA embedding request failed: {exc}",
                code="nvidia_http_error",
            ) from exc


nvidia_provider = NVIDIAProvider()
