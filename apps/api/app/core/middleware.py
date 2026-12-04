from __future__ import annotations

import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import get_logger, request_id_ctx
from app.core.redis import rate_limit_increment

logger = get_logger(__name__)

_EXCLUDED_PATHS = {"/health", "/health/live", "/health/ready", "/docs", "/redoc", "/openapi.json"}


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get(settings.request_id_header)
        request_id = incoming if incoming and len(incoming) <= 128 else str(uuid.uuid4())
        token = request_id_ctx.set(request_id)
        request.state.request_id = request_id
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except AppError:
            raise
        except Exception:
            logger.exception("Unhandled request error")
            raise
        finally:
            request_id_ctx.reset(token)
        duration_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers[settings.request_id_header] = request_id
        logger.info(
            "%s %s -> %s in %sms",
            request.method,
            request.url.path,
            getattr(response, "status_code", "?"),
            duration_ms,
            extra={"request_id": request_id},
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cache-Control", "no-store")
        return response


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > settings.max_request_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": "Request body is too large",
                                "details": {"max_bytes": settings.max_request_body_bytes},
                                "request_id": getattr(request.state, "request_id", None),
                            }
                        },
                    )
            except ValueError:
                pass
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """General API rate limit by client IP.

    Auth endpoints have a stricter dependency-level limit. Health and docs are
    excluded. If Redis is unavailable, the request is allowed and a warning is
    logged; auth limits fail closed in their own dependency.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.rate_limit_enabled or request.url.path in _EXCLUDED_PATHS:
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        bucket = int(time.time() // 60)
        key = f"rl:api:{client_ip}:{bucket}"
        try:
            count = rate_limit_increment(key, 120)
        except Exception:
            logger.warning("Rate limiter unavailable; allowing request")
            return await call_next(request)
        if count > settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Too many requests. Try again shortly.",
                        "details": {"limit_per_minute": settings.rate_limit_per_minute},
                        "request_id": getattr(request.state, "request_id", None),
                    }
                },
                headers={"Retry-After": "60"},
            )
        return await call_next(request)
