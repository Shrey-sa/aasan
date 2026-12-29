"""Connects our errors and request tracing to the web framework."""

import re
from http import HTTPStatus
from time import perf_counter
from typing import Annotated, Any
from uuid import uuid4

import structlog
from fastapi import FastAPI, Query
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from aasan.shared.errors import AppError

REQUEST_ID_HEADER = "X-Request-ID"
SAFE_REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
# For lists that are read page by page.
PageNumber = Annotated[int, Query(ge=1, le=10_000)]
PageSize = Annotated[int, Query(ge=1, le=50)]
DEFAULT_PAGE_SIZE = 12
QUIET_PATHS = frozenset({"/healthz", "/readyz"})

log = structlog.get_logger()


class ErrorDetails(BaseModel):
    code: str
    message: str
    request_id: str
    fields: dict[str, str] | None = None


class ErrorResponse(BaseModel):
    """The one shape that every error has."""

    error: ErrorDetails


def errors(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Describe the errors that a route can answer with, for the API description."""
    return {
        status: {"model": ErrorResponse, "description": HTTPStatus(status).phrase}
        for status in statuses
    }


def error_response(error: AppError, request_id: str) -> JSONResponse:
    details = ErrorDetails(
        code=error.code, message=error.message, request_id=request_id, fields=error.fields or None
    )
    body = ErrorResponse(error=details).model_dump(exclude_none=True)
    return JSONResponse(body, status_code=error.status)


class RequestTracingMiddleware:
    """Gives each request an ID, logs the outcome and hides unexpected errors."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        request_id = _choose_request_id(Headers(scope=scope).get(REQUEST_ID_HEADER))
        scope.setdefault("state", {})["request_id"] = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = perf_counter()
        status: int | None = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self._app(scope, receive, send_with_id)
        except Exception:
            log.exception("unexpected_error")
            if status is not None:
                raise  # Part of the response has gone, so it cannot be replaced.
            hidden = AppError(
                "internal_error", 500, "Something went wrong on our side. Please try again."
            )
            await error_response(hidden, request_id)(scope, receive, send_with_id)
        finally:
            if scope["path"] not in QUIET_PATHS:
                # The path only: query text can hold codes and personal details.
                log.info(
                    "request_finished",
                    method=scope["method"],
                    path=scope["path"],
                    status=status,
                    duration_ms=round((perf_counter() - started) * 1000, 1),
                )


def install_web(app: FastAPI) -> None:
    """Add request tracing and the standard error format to an app."""
    app.add_middleware(RequestTracingMiddleware)
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_invalid_input)
    app.add_exception_handler(HTTPException, _handle_http_error)


def _choose_request_id(offered: str | None) -> str:
    """Keep the caller's ID only if it is safe to write into logs."""
    if offered and SAFE_REQUEST_ID.fullmatch(offered):
        return offered
    return uuid4().hex


async def _handle_app_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, AppError)  # noqa: S101 - tells the type checker what FastAPI ensures
    return error_response(error, request.state.request_id)


async def _handle_invalid_input(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)  # noqa: S101 - as above
    fields: dict[str, str] = {}
    for problem in error.errors():
        source, *path = problem["loc"]
        broken_body = problem["type"] == "json_invalid"
        name = ".".join(map(str, path)) if path and not broken_body else str(source)
        fields.setdefault(name, problem["msg"])
    invalid = AppError("invalid_input", 422, "Some of the details are not valid.", fields)
    return error_response(invalid, request.state.request_id)


async def _handle_http_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)  # noqa: S101 - as above
    known = HTTPStatus(error.status_code)
    response = error_response(
        AppError(known.name.lower(), known.value, known.phrase), request.state.request_id
    )
    response.headers.update(error.headers or {})
    return response
