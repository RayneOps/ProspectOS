"""Web search providers. Search only discovers candidate pages; fetching, extraction and verification are separate."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import settings
from app.core.errors import ProviderError, ProviderNotConfiguredError


@dataclass
class SearchHit:
    url: str
    title: str
    snippet: str


class SearchProvider(Protocol):
    key: str

    def search(self, query: str, *, country: str | None, count: int) -> list[SearchHit]: ...


class BraveSearch:
    key = "brave_search"
    _URL = "https://api.search.brave.com/res/v1/web/search"

    def search(self, query: str, *, country: str | None, count: int) -> list[SearchHit]:
        params = {"q": query[:400], "count": max(1, min(count, 20))}
        if country and len(country) == 2:
            params["country"] = country.upper()
        try:
            with httpx.Client(timeout=settings.data_provider_timeout) as client:
                resp = client.get(self._URL, params=params, headers={
                    "X-Subscription-Token": settings.brave_search_api_key, "Accept": "application/json"})
        except httpx.HTTPError as exc:
            raise ProviderError("The search provider could not be reached", code="provider_error") from exc
        if resp.status_code == 429:
            raise ProviderError("The search provider's rate limit was reached. Try again later.", code="provider_rate_limited")
        if resp.status_code != 200:
            raise ProviderError(f"The search provider returned status {resp.status_code}", code="provider_error")
        results = ((resp.json().get("web") or {}).get("results")) or []
        return [SearchHit(url=str(r.get("url") or ""), title=str(r.get("title") or ""),
                          snippet=str(r.get("description") or "")) for r in results if r.get("url")]


def get_search_provider() -> SearchProvider | None:
    """The configured search provider, or None. Nothing is substituted when it is missing."""
    if settings.brave_search_api_key:
        return BraveSearch()
    return None


def require_search_provider() -> SearchProvider:
    provider = get_search_provider()
    if provider is None:
        raise ProviderNotConfiguredError(
            "Web search is not set up, so this search cannot find new companies by itself. You can still import a CSV "
            "or paste company websites.", code="search_provider_not_configured")
    return provider
