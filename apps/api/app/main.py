from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("prospectos.api")


def create_app() -> FastAPI:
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

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[settings.request_id_header],
    )

    @app.middleware("http")
    async def request_lifecycle_middleware(request: Request, call_next: Any) -> Response:
        request_id = request.headers.get(settings.request_id_header) or str(uuid.uuid4())
        start_time = time.perf_counter()

        response = await call_next(request)

        duration_ms = (time.perf_counter() - start_time) * 1000
        response.headers[settings.request_id_header] = request_id

        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        request_id = request.headers.get(settings.request_id_header, "-")
        content = {
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
                "request_id": request_id,
            }
        }
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = request.headers.get(settings.request_id_header, "-")
        content = {
            "error": {
                "code": "validation_error",
                "message": "Request validation failed",
                "details": exc.errors(),
                "request_id": request_id,
            }
        }
        return JSONResponse(status_code=422, content=content)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = request.headers.get(settings.request_id_header, "-")
        logger.exception("Unhandled server exception: %s", exc, extra={"request_id": request_id})
        content = {
            "error": {
                "code": "internal_error",
                "message": "An internal server error occurred",
                "details": None,
                "request_id": request_id,
            }
        }
        return JSONResponse(status_code=500, content=content)

    @app.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "healthy", "service": settings.app_name, "version": settings.app_version}

    from app.api.v1.auth import router as auth_router
    from app.api.v1.analytics import router as analytics_router
    from app.api.v1.business import router as business_router
    from app.api.v1.icps import router as icps_router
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
    app.include_router(prospecting_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
