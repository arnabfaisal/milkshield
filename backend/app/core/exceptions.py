"""Structured domain exception types and FastAPI error handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class MilkShieldDomainError(Exception):
    """Base structured domain exception."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "ERR_DOMAIN"

    def __init__(self, message: str, *, error_code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code


class DomainUnauthorizedError(MilkShieldDomainError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "ERR_UNAUTHORIZED"


class DomainForbiddenError(MilkShieldDomainError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "ERR_FORBIDDEN"


class DomainNotFoundError(MilkShieldDomainError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "ERR_NOT_FOUND"


class DomainConflictError(MilkShieldDomainError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "ERR_CONFLICT"


class DomainRateLimitError(MilkShieldDomainError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "ERR_RATE_LIMITED"


class DomainServiceUnavailableError(MilkShieldDomainError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "ERR_SERVICE_UNAVAILABLE"


def register_exception_handlers(app: FastAPI) -> None:
    """Register structured JSON exception handlers on the FastAPI application."""

    @app.exception_handler(MilkShieldDomainError)
    async def handle_domain_error(_: Request, exc: MilkShieldDomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.error_code,
                "detail": exc.message,
            },
        )
