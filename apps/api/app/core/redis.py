from __future__ import annotations

from typing import Any

import redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
        )
    return _client


def redis_health() -> tuple[bool, str | None]:
    try:
        return bool(get_redis().ping()), None
    except Exception as exc:  # pragma: no cover - depends on environment
        logger.warning("Redis health check failed: %s", exc)
        return False, "Redis is unavailable"


def rate_limit_increment(key: str, window_seconds: int) -> int:
    """Increment a fixed-window counter and return the current count."""
    client = get_redis()
    pipe = client.pipeline()
    pipe.incr(key, 1)
    pipe.expire(key, window_seconds, nx=True)
    count, _ = pipe.execute()
    return int(count)


def rate_limit_peek(key: str) -> int:
    value = get_redis().get(key)
    return int(value) if value else 0


def cache_set_json(key: str, value: Any, ttl_seconds: int) -> None:
    import json

    get_redis().setex(key, ttl_seconds, json.dumps(value, default=str))


def cache_get_json(key: str) -> Any | None:
    import json

    raw = get_redis().get(key)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None
