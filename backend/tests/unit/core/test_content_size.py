"""Tests for ContentSizeLimitMiddleware."""

from __future__ import annotations

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.core.middleware import ContentSizeLimitMiddleware


def _make_app(max_bytes: int = 100) -> FastAPI:
    app = FastAPI()
    app.add_middleware(ContentSizeLimitMiddleware, max_bytes=max_bytes)
    register_error_handlers(app)

    @app.post("/upload")
    async def _upload(request: Request) -> dict:
        body = await request.body()
        return {"size": len(body)}

    @app.get("/test")
    async def _test() -> dict:
        return {"ok": True}

    return app


class TestContentSizeLimit:
    """Content-Length-based rejection (eager check)."""

    def test_below_limit(self) -> None:
        client = TestClient(_make_app(max_bytes=100))
        resp = client.post("/upload", content=b"x" * 50)
        assert resp.status_code == 200
        assert resp.json()["size"] == 50

    def test_at_limit(self) -> None:
        client = TestClient(_make_app(max_bytes=100))
        resp = client.post("/upload", content=b"x" * 100)
        assert resp.status_code == 200
        assert resp.json()["size"] == 100

    def test_above_limit_rejected(self) -> None:
        client = TestClient(_make_app(max_bytes=100))
        resp = client.post("/upload", content=b"x" * 200)
        assert resp.status_code == 413
        body = resp.json()
        assert body["error"] == "request_too_large"
        assert "detail" in body

    def test_get_request_passes(self) -> None:
        client = TestClient(_make_app(max_bytes=100))
        resp = client.get("/test")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True

    def test_empty_post_passes(self) -> None:
        client = TestClient(_make_app(max_bytes=100))
        resp = client.post("/upload", content=b"")
        assert resp.status_code == 200
        assert resp.json()["size"] == 0


class TestContentSizeLimitASGI:
    """Direct ASGI-level tests for edge cases."""

    @pytest.mark.anyio
    async def test_invalid_content_length_rejected(self) -> None:
        responses: list[dict] = []

        async def mock_app(scope, receive, send):
            pass

        async def mock_receive():
            return {"type": "http.request", "body": b""}

        async def mock_send(message):
            responses.append(message)

        middleware = ContentSizeLimitMiddleware(mock_app, max_bytes=100)
        scope = {
            "type": "http",
            "headers": [(b"content-length", b"not-a-number")],
        }

        await middleware(scope, mock_receive, mock_send)

        assert responses[0]["status"] == 413

    @pytest.mark.anyio
    async def test_overflow_content_length_rejected(self) -> None:
        responses: list[dict] = []

        async def mock_app(scope, receive, send):
            pass

        async def mock_receive():
            return {"type": "http.request", "body": b""}

        async def mock_send(message):
            responses.append(message)

        middleware = ContentSizeLimitMiddleware(mock_app, max_bytes=100)
        scope = {
            "type": "http",
            "headers": [(b"content-length", b"99999999999999999999999999999")],
        }

        await middleware(scope, mock_receive, mock_send)

        assert responses[0]["status"] == 413

    @pytest.mark.anyio
    async def test_streamed_body_above_limit(self) -> None:
        from app.core.exceptions import RequestTooLargeError

        async def mock_app(scope, receive, send):
            msg = await receive()
            _ = msg.get("body", b"")

        messages = iter(
            [
                {"type": "http.request", "body": b"x" * 200, "more_body": False},
            ]
        )

        async def mock_receive():
            return next(messages)

        async def mock_send(message):
            pass

        middleware = ContentSizeLimitMiddleware(mock_app, max_bytes=100)
        scope = {"type": "http", "headers": []}

        with pytest.raises(RequestTooLargeError):
            await middleware(scope, mock_receive, mock_send)

    @pytest.mark.anyio
    async def test_multi_chunk_cumulative_exceeds_limit(self) -> None:
        from app.core.exceptions import RequestTooLargeError

        chunks = iter(
            [
                {"type": "http.request", "body": b"x" * 60, "more_body": True},
                {"type": "http.request", "body": b"x" * 60, "more_body": False},
            ]
        )

        async def mock_app(scope, receive, send):
            await receive()
            await receive()

        async def mock_receive():
            return next(chunks)

        async def mock_send(message):
            pass

        middleware = ContentSizeLimitMiddleware(mock_app, max_bytes=100)
        scope = {"type": "http", "headers": []}

        with pytest.raises(RequestTooLargeError):
            await middleware(scope, mock_receive, mock_send)

    @pytest.mark.anyio
    async def test_non_http_scope_passthrough(self) -> None:
        called = False

        async def mock_app(scope, receive, send):
            nonlocal called
            called = True

        middleware = ContentSizeLimitMiddleware(mock_app, max_bytes=100)
        scope = {"type": "websocket"}

        await middleware(scope, None, None)
        assert called
