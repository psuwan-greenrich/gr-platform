from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.integrations.http import IntegrationError


def problem_response(
    *,
    status: int,
    title: str,
    detail: str,
    instance: str,
    problem_type: str = "about:blank",
    errors: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    """Build an RFC 9457 Problem Details JSON response."""
    payload: dict[str, Any] = {
        "type": problem_type,
        "title": title,
        "status": status,
        "detail": detail,
        "instance": instance,
    }
    if errors is not None:
        payload["errors"] = errors
    return JSONResponse(
        status_code=status,
        content=payload,
        media_type="application/problem+json",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register RFC 9457 exception handlers on the FastAPI app."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        try:
            title = HTTPStatus(exc.status_code).phrase
        except ValueError:
            title = "Error"
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return problem_response(
            status=exc.status_code,
            title=title,
            detail=detail,
            instance=str(request.url.path),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return problem_response(
            status=422,
            title="Unprocessable Content",
            detail="Request validation failed",
            instance=str(request.url.path),
            problem_type="https://greenrich.iiot/problems/validation-error",
            errors=[dict(err) for err in exc.errors()],
        )

    @app.exception_handler(IntegrationError)
    async def integration_exception_handler(
        request: Request, exc: IntegrationError
    ) -> JSONResponse:
        try:
            title = HTTPStatus(exc.status_code).phrase
        except ValueError:
            title = "Service Unavailable"
        return problem_response(
            status=exc.status_code,
            title=title,
            detail=exc.detail,
            instance=str(request.url.path),
            problem_type=f"https://greenrich.iiot/problems/integration/{exc.service}",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, _exc: Exception) -> JSONResponse:
        return problem_response(
            status=500,
            title="Internal Server Error",
            detail="An unexpected internal error occurred",
            instance=str(request.url.path),
        )
