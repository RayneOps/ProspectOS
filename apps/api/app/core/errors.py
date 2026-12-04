from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for expected application errors.

    Routers and services raise these; the global handler converts them into the
    documented error envelope. Unexpected exceptions are logged and returned as
    a generic 500 without internal details.
    """

    status_code = 400
    code = "bad_request"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class WorkspaceForbiddenError(ForbiddenError):
    code = "workspace_forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


class ProviderNotConfiguredError(AppError):
    status_code = 409
    code = "provider_not_configured"


class ProviderError(AppError):
    status_code = 502
    code = "provider_error"


class DependencyUnavailableError(AppError):
    status_code = 503
    code = "dependency_unavailable"


class ApprovalRequiredError(AppError):
    status_code = 409
    code = "approval_required"
