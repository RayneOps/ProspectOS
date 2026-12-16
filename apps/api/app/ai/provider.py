from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import ProviderError, ProviderNotConfiguredError

logger = logging.getLogger("prospectos.ai")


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
            **settings.chat_extra_body,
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
                    # The provider's body can repeat the prompt, so it is neither returned nor logged.
                    logger.warning("NVIDIA chat API returned status %s for model %s", resp.status_code, model)
                    raise ProviderError(
                        f"The AI provider returned status {resp.status_code}",
                        code="nvidia_chat_error",
                        details={"status_code": resp.status_code},
                    )
                return resp.json()
        except httpx.HTTPError as exc:
            logger.warning("NVIDIA chat request failed: %s", type(exc).__name__)
            raise ProviderError("The AI provider could not be reached", code="nvidia_http_error") from exc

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
                        f"The AI provider returned status {resp.status_code}",
                        code="nvidia_embedding_error",
                    )
                data = resp.json()
                return [item["embedding"] for item in data.get("data", [])]
        except httpx.HTTPError as exc:
            raise ProviderError(
                "The AI provider could not be reached",
                code="nvidia_http_error",
            ) from exc


nvidia_provider = NVIDIAProvider()
