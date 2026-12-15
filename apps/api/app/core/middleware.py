from __future__ import annotations

import logging
import time
import uuid

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.logging import get_logger, request_id_ctx
from app.core.redis import rate_limit_increment

logger = get_logger(__name__)

_EXCLUDED_PATHS = {"/health", "/health/live", "/health/ready", "/docs", "/redoc", "/openapi.json"}


def error_body(code: str, message: str, details: object, request_id: str | None) -> dict:
    return {"error": {"code": code, "message": message, "details": details, "request_id": request_id}}


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Gives every request an id, logs it, and turns an unexpected failure into a plain 500.

    The 500 is built here, inside the CORS layer, so the browser can read it.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get(settings.request_id_header)
        request_id = incoming if incoming and len(incoming) <= 128 else str(uuid.uuid4())
        token = request_id_ctx.set(request_id)
        request.state.request_id = request_id
        start = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                logger.exception("Unhandled request error")
                response = JSONResponse(
                    status_code=500,
                    content=error_body("internal_error", "An internal server error occurred", None, request_id),
                )
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
            response.headers[settings.request_id_header] = request_id
            logger.log(
                logging.DEBUG if request.url.path in _EXCLUDED_PATHS else logging.INFO,
                "%s %s -> %s in %sms", request.method, request.url.path, response.status_code, duration_ms,
            )
            return response
        finally:
            request_id_ctx.reset(token)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cache-Control", "no-store")
        return response


class BodySizeLimitMiddleware:
    """Counts the bytes actually received, so a missing or false Content-Length cannot bypass the limit."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = settings.max_request_body_bytes
        messages: list[Message] = []
        size = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                break
            size += len(message.get("body", b""))
            if size > limit:
                response = JSONResponse(
                    status_code=413,
                    content=error_body("payload_too_large", "Request body is too large", {"max_bytes": limit},
                                       scope.get("state", {}).get("request_id")),
                )
                await response(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """General API rate limit by client IP.

    Auth endpoints have a stricter dependency-level limit. Health and docs are
    excluded. If Redis is unavailable, the request is allowed and a warning is
    logged; auth limits fail closed in production in their own dependency.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.rate_limit_enabled or request.url.path in _EXCLUDED_PATHS:
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        key = f"prospectos:rl:api:{client_ip}:{int(time.time() // 60)}"
        try:
            count = await run_in_threadpool(rate_limit_increment, key, 120)
        except Exception:
            logger.warning("Rate limiter unavailable; allowing request")
            return await call_next(request)
        if count > settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content=error_body("rate_limited", "Too many requests. Try again shortly.",
                                   {"limit_per_minute": settings.rate_limit_per_minute},
                                   getattr(request.state, "request_id", None)),
                headers={"Retry-After": "60"},
            )
        return await call_next(request)
