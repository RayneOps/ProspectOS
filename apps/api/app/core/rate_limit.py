from __future__ import annotations

import time

from fastapi import Request

from app.core.config import settings
from app.core.errors import DependencyUnavailableError, RateLimitedError
from app.core.logging import get_logger
from app.core.redis import rate_limit_increment

logger = get_logger(__name__)


def client_ip(request: Request) -> str:
    # Behind a proxy, run uvicorn with --proxy-headers and --forwarded-allow-ips so this is the real client.
    return request.client.host if request.client else "unknown"


def enforce_auth_rate_limit(request: Request, scope: str) -> None:
    """Fixed one-minute window per client IP for credential endpoints.

    Fails open in development when Redis is down, and closed in production so the limit cannot be bypassed.
    """
    if not settings.rate_limit_enabled:
        return
    window = int(time.time() // 60)
    key = f"prospectos:rl:{scope}:{client_ip(request)}:{window}"
    try:
        count = rate_limit_increment(key, 60)
    except Exception as exc:  # Redis unavailable
        logger.warning("Auth rate limiter unavailable: %s", exc)
        if settings.is_production:
            raise DependencyUnavailableError("Service temporarily unavailable. Please try again shortly.") from exc
        return
    if count > settings.auth_rate_limit_per_minute:
        raise RateLimitedError(
            "Too many attempts. Please wait a minute and try again.",
            details={"retry_after_seconds": 60},
        )
