"""RFC 7807 Problem Details Exception Hierarchy and Handlers."""

from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Base exception returning RFC 7807 Problem Details."""

    def __init__(
        self,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        title: str = "Internal Server Error",
        detail: str = "An unexpected error occurred processing your request.",
        type_: str = "about:blank",
        invalid_params: dict[str, Any] | None = None,
    ):
        super().__init__(detail)
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.type_ = type_
        self.invalid_params = invalid_params or {}


class NotFoundException(AppException):
    def __init__(self, detail: str = "Requested resource not found"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Resource Not Found",
            detail=detail,
            type_="https://triageflow.io/errors/not-found",
        )


class UnauthorizedException(AppException):
    def __init__(self, detail: str = "Authentication credentials required or invalid"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            title="Unauthorized",
            detail=detail,
            type_="https://triageflow.io/errors/unauthorized",
        )


class ForbiddenException(AppException):
    def __init__(self, detail: str = "You do not have permission to access this resource"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            title="Forbidden",
            detail=detail,
            type_="https://triageflow.io/errors/forbidden",
        )


class ConflictException(AppException):
    def __init__(self, detail: str = "Resource conflict detected"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            title="Conflict",
            detail=detail,
            type_="https://triageflow.io/errors/conflict",
        )


async def app_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Serialize AppException to RFC 7807 Problem Details JSON."""
    if isinstance(exc, AppException):
        payload = {
            "type": exc.type_,
            "title": exc.title,
            "status": exc.status_code,
            "detail": exc.detail,
            "instance": request.url.path,
        }
        if exc.invalid_params:
            payload["invalid-params"] = exc.invalid_params

        return JSONResponse(
            status_code=exc.status_code,
            content=payload,
            headers={"Content-Type": "application/problem+json"},
        )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": "https://triageflow.io/errors/internal",
            "title": "Internal Server Error",
            "status": 500,
            "detail": "An unexpected internal server error occurred.",
            "instance": request.url.path,
        },
        headers={"Content-Type": "application/problem+json"},
    )
