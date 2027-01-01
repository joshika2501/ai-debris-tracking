"""Request middleware for observability and security.

Adds:
  - Correlation ID (X-Request-ID header, validated and generated if absent)
  - Request latency logging
  - Latency header in response (X-Response-Time-Ms)
  - Request body size enforcement (ContentSizeLimitMiddleware)
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextvars import ContextVar
from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

if TYPE_CHECKING:
    from starlette.middleware.base import RequestResponseEndpoint

logger = logging.getLogger(__name__)

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")

_VALID_ID_RE = re.compile(r"^[a-zA-Z0-9\-_.]{1,128}$")


def _sanitize_request_id(raw: str | None) -> str:
    """Return *raw* if it is a safe correlation ID, otherwise generate one."""
    if raw and _VALID_ID_RE.fullmatch(raw):
        return raw
    return uuid.uuid4().hex


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach a correlation ID to every request and log latency."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        rid = _sanitize_request_id(request.headers.get("x-request-id"))
        token = request_id_ctx.set(rid)
        # Reset only on the success path. On unhandled exceptions the value
        # must stay set because FastAPI routes the Exception handler to
        # ServerErrorMiddleware, which runs *outside* BaseHTTPMiddleware —
        # after dispatch's finally block. Resetting here would clear the ID
        # before that handler reads it.
        completed = False
        try:
            start = time.monotonic()
            response: Response = await call_next(request)
            elapsed_ms = (time.monotonic() - start) * 1000

            response.headers["x-request-id"] = rid
            response.headers["x-response-time-ms"] = f"{elapsed_ms:.1f}"

            logger.info(
                "%s %s -> %d (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
                extra={
                    "extra_fields": {
                        "request_id": rid,
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "latency_ms": round(elapsed_ms, 1),
                    }
                },
            )
            completed = True
            return response
        finally:
            if completed:
                request_id_ctx.reset(token)


class ContentSizeLimitMiddleware:
    """ASGI middleware enforcing a maximum request body size.

    Checks ``Content-Length`` eagerly and rejects with HTTP 413 before the
    application sees the request.  For chunked/streamed bodies without
    ``Content-Length``, wraps the ASGI receive callable to count bytes and
    raises ``RequestTooLargeError`` when the limit is exceeded.
    """

    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        for header_name, header_value in scope.get("headers", []):
            if header_name == b"content-length":
                try:
                    if int(header_value) > self.max_bytes:
                        await self._send_413(send)
                        return
                except (ValueError, OverflowError):
                    await self._send_413(send)
                    return
                break

        received = 0

        async def sized_receive() -> dict:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received += len(body)
                if received > self.max_bytes:
                    from app.core.exceptions import RequestTooLargeError

                    raise RequestTooLargeError(
                        "Request body exceeds the maximum allowed size.",
                    )
            return message

        await self.app(scope, sized_receive, send)

    @staticmethod
    async def _send_413(send: Send) -> None:
        body = (
            b'{"error":"request_too_large",'
            b'"detail":"Request body exceeds the maximum allowed size."}'
        )
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    [b"content-type", b"application/json"],
                    [b"content-length", str(len(body)).encode()],
                ],
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": body,
            }
        )
