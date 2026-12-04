from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from app.core.config import settings

request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)
user_id_ctx: ContextVar[str | None] = ContextVar("user_id", default=None)
workspace_id_ctx: ContextVar[str | None] = ContextVar("workspace_id", default=None)

_SENSITIVE_KEYS = {
    "password",
    "current_password",
    "new_password",
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "authorization",
    "cookie",
    "secret",
    "config",
    "config_encrypted",
    "nvidia_api_key",
    "hunter_api_key",
    "companies_house_api_key",
    "resend_api_key",
}


def redact(value: Any, depth: int = 0) -> Any:
    """Recursively redact secrets from a structure before logging."""
    if depth > 6:
        return "[depth-limit]"
    if isinstance(value, dict):
        return {
            key: ("[redacted]" if str(key).lower() in _SENSITIVE_KEYS else redact(item, depth + 1))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item, depth + 1) for item in value[:50]]
    if isinstance(value, str) and len(value) > 2000:
        return value[:2000] + "...[truncated]"
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("request_id", "user_id", "workspace_id", "task_id", "agent_run_id"):
            value = getattr(record, key, None)
            if value:
                payload[key] = value
        if not payload.get("request_id"):
            rid = request_id_ctx.get()
            if rid:
                payload["request_id"] = rid
        if not payload.get("user_id"):
            uid = user_id_ctx.get()
            if uid:
                payload["user_id"] = uid
        if not payload.get("workspace_id"):
            wid = workspace_id_ctx.get()
            if wid:
                payload["workspace_id"] = wid
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        extra = getattr(record, "extra_data", None)
        if extra:
            payload["data"] = redact(extra)
        return json.dumps(payload, default=str)


class PlainFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = f"{record.levelname} {record.name}: {record.getMessage()}"
        rid = getattr(record, "request_id", None) or request_id_ctx.get()
        if rid:
            base = f"[{rid}] {base}"
        if record.exc_info:
            base = f"{base}\n{self.formatException(record.exc_info)}"
        return base


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if settings.log_json else PlainFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
