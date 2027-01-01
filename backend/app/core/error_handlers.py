"""FastAPI exception handlers for the application error hierarchy.

These functions are *defined* here but *registered* on the FastAPI app
in ``main.py`` during the integration step.  This keeps the core module
from importing or depending on the application entry point.

Registration (to be added to main.py by the integration PR)::

    from app.core.error_handlers import register_error_handlers
    register_error_handlers(app)
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.requests import Request

from app.core.exceptions import DebrisAIError
from app.core.middleware import request_id_ctx

logger = logging.getLogger(__name__)


async def _handle_debris_ai_error(
    request: Request,
    exc: DebrisAIError,
) -> JSONResponse:
    """Map any ``DebrisAIError`` to a structured JSON error response.

    Internal context is logged but never sent to the client.
    """
    rid = request_id_ctx.get("")
    logger.error(
        "%s: %s",
        exc.code,
        exc.detail,
        extra={"extra_fields": {**exc.context, "request_id": rid}},
        exc_info=exc.__cause__,
    )
    body: dict = {
        "error": exc.code,
        "detail": exc.detail,
    }
    if rid:
        body["request_id"] = rid
    return JSONResponse(status_code=exc.status_code, content=body)


async def _handle_unhandled_error(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Catch-all for unexpected exceptions.

    Logs the full traceback but returns only a generic message to the
    client so that internal details are never exposed.
    """
    rid = request_id_ctx.get("")
    logger.exception(
        "Unhandled exception on %s %s",
        request.method,
        request.url.path,
        extra={"extra_fields": {"request_id": rid}},
    )
    body: dict = {
        "error": "internal_error",
        "detail": "An unexpected error occurred.",
    }
    if rid:
        body["request_id"] = rid
    return JSONResponse(status_code=500, content=body)


def register_error_handlers(app: FastAPI) -> None:
    """Register all application error handlers on the FastAPI instance.

    Call this once from ``main.py`` after creating the app.
    """
    app.add_exception_handler(DebrisAIError, _handle_debris_ai_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _handle_unhandled_error)  # type: ignore[arg-type]
