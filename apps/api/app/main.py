from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.errors import AppError, DependencyUnavailableError
from app.core.logging import configure_logging
from app.core.middleware import (
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
    error_body,
)
from app.core.redis import redis_health
from app.db.session import engine

logger = logging.getLogger("prospectos.api")


def create_app() -> FastAPI:
    configure_logging()
    problems = settings.validate_runtime_secrets()
    if problems:
        raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="ProspectOS Autonomous GTM Operating System API",
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
    )

    # The last middleware added is the outermost. CORS stays outermost so error responses are readable.
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[settings.request_id_header],
    )

    def respond(request: Request, status: int, code: str, message: str, details: Any) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(status_code=status, content=error_body(code, message, details, request_id))

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return respond(request, exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only where and why. The submitted values can hold passwords and are never echoed back.
        details = [{"loc": list(e.get("loc", ())), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
        return respond(request, 422, "validation_error", "Request validation failed", details)

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        # Two requests creating the same record at once: the database constraint decides.
        logger.warning("Constraint violation on %s", request.url.path)
        return respond(request, 409, "conflict", "That record already exists or was just changed. Refresh and try again.", None)

    @app.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "healthy", "service": settings.app_name, "version": settings.app_version}

    @app.get("/health/live")
    def liveness() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    def readiness() -> dict[str, str]:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as exc:
            logger.warning("Database readiness check failed: %s", type(exc).__name__)
            raise DependencyUnavailableError("Database is unavailable") from exc
        ok, reason = redis_health()
        if not ok:
            raise DependencyUnavailableError(reason or "Redis is unavailable")
        return {"status": "ready"}

    from app.api.v1.auth import router as auth_router
    from app.api.v1.analytics import router as analytics_router
    from app.api.v1.business import router as business_router
    from app.api.v1.icps import router as icps_router
    from app.api.v1.knowledge import router as knowledge_router
    from app.api.v1.usage import router as usage_router
    from app.api.v1.assistant import router as assistant_router
    from app.api.v1.pipeline import router as pipeline_router
    from app.api.v1.sources import router as sources_router
    from app.api.v1.reports import router as reports_router
    from app.api.v1.data import router as data_router
    from app.api.v1.workflow import router as workflow_router
    from app.api.v1.outreach import router as outreach_router
    from app.api.v1.opportunities import router as opportunities_router
    from app.api.v1.people import router as people_router
    from app.api.v1.discovery import router as discovery_router
    from app.api.v1.market import router as market_router
    from app.api.v1.members import router as members_router
    from app.api.v1.prospecting import router as prospecting_router
    from app.api.v1.workspaces import router as workspaces_router

    app.include_router(auth_router, prefix=settings.api_v1_prefix)
    app.include_router(workspaces_router, prefix=settings.api_v1_prefix)
    app.include_router(business_router, prefix=settings.api_v1_prefix)
    app.include_router(analytics_router, prefix=settings.api_v1_prefix)
    app.include_router(market_router, prefix=settings.api_v1_prefix)
    app.include_router(members_router, prefix=settings.api_v1_prefix)
    app.include_router(icps_router, prefix=settings.api_v1_prefix)
    app.include_router(knowledge_router, prefix=settings.api_v1_prefix)
    app.include_router(usage_router, prefix=settings.api_v1_prefix)
    app.include_router(assistant_router, prefix=settings.api_v1_prefix)
    app.include_router(pipeline_router, prefix=settings.api_v1_prefix)
    app.include_router(sources_router, prefix=settings.api_v1_prefix)
    app.include_router(reports_router, prefix=settings.api_v1_prefix)
    app.include_router(data_router, prefix=settings.api_v1_prefix)
    app.include_router(workflow_router, prefix=settings.api_v1_prefix)
    app.include_router(outreach_router, prefix=settings.api_v1_prefix)
    app.include_router(opportunities_router, prefix=settings.api_v1_prefix)
    app.include_router(people_router, prefix=settings.api_v1_prefix)
    app.include_router(discovery_router, prefix=settings.api_v1_prefix)
    app.include_router(prospecting_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
