"""Tests for request middleware — correlation IDs, validation and latency."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.core.middleware import RequestIdMiddleware, request_id_ctx


def _make_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)

    @app.get("/test")
    async def _test() -> dict:
        return {"ok": True}

    return app


def _make_app_with_context() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)

    @app.get("/context-id")
    async def _context_id() -> dict:
        return {"context_id": request_id_ctx.get("")}

    @app.get("/slow-id")
    async def _slow_id() -> dict:
        await asyncio.sleep(0.05)
        return {"context_id": request_id_ctx.get("")}

    return app


class TestRequestIdMiddleware:
    def test_generates_request_id(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test")
        assert resp.status_code == 200
        assert "x-request-id" in resp.headers
        assert len(resp.headers["x-request-id"]) > 0

    def test_echoes_provided_request_id(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test", headers={"x-request-id": "my-trace-123"})
        assert resp.headers["x-request-id"] == "my-trace-123"

    def test_response_time_header_present(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test")
        assert "x-response-time-ms" in resp.headers
        ms = float(resp.headers["x-response-time-ms"])
        assert ms >= 0

    def test_different_requests_get_different_ids(self) -> None:
        client = TestClient(_make_app())
        ids = {client.get("/test").headers["x-request-id"] for _ in range(5)}
        assert len(ids) == 5


class TestCorrelationIdValidation:
    """Incoming X-Request-ID values are validated and sanitised."""

    def test_oversized_id_replaced(self) -> None:
        client = TestClient(_make_app())
        long_id = "a" * 200
        resp = client.get("/test", headers={"x-request-id": long_id})
        assert resp.headers["x-request-id"] != long_id
        assert len(resp.headers["x-request-id"]) == 32

    def test_newline_in_id_replaced(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test", headers={"x-request-id": "abc\ndef"})
        assert "\n" not in resp.headers["x-request-id"]
        assert len(resp.headers["x-request-id"]) == 32

    def test_invalid_chars_replaced(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test", headers={"x-request-id": "abc<script>"})
        assert resp.headers["x-request-id"] != "abc<script>"
        assert len(resp.headers["x-request-id"]) == 32

    def test_valid_formats_accepted(self) -> None:
        client = TestClient(_make_app())
        for valid_id in ["abc-123", "request.id.456", "trace_id_789", "A" * 128]:
            resp = client.get("/test", headers={"x-request-id": valid_id})
            assert resp.headers["x-request-id"] == valid_id

    def test_generated_id_is_hex_uuid(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test")
        rid = resp.headers["x-request-id"]
        assert len(rid) == 32
        int(rid, 16)

    def test_empty_id_replaced(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/test", headers={"x-request-id": ""})
        assert len(resp.headers["x-request-id"]) == 32


class TestContextVarIsolation:
    """ContextVar is reset after each request."""

    def test_context_cleared_after_request(self) -> None:
        client = TestClient(_make_app_with_context())
        resp = client.get("/context-id", headers={"x-request-id": "trace-1"})
        assert resp.json()["context_id"] == "trace-1"
        assert request_id_ctx.get("") == ""

    @pytest.mark.anyio
    async def test_concurrent_requests_isolated(self) -> None:
        app = _make_app_with_context()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            results = await asyncio.gather(
                client.get("/slow-id", headers={"x-request-id": "req-A"}),
                client.get("/slow-id", headers={"x-request-id": "req-B"}),
            )

        ids = {r.json()["context_id"] for r in results}
        assert ids == {"req-A", "req-B"}


class TestExceptionPathIsolation:
    """ContextVar remains correct across success → exception → success."""

    def test_sequential_isolation_across_exception(self) -> None:
        """After an unhandled exception, the next request gets its own ID."""
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        register_error_handlers(app)

        @app.get("/ok")
        async def _ok() -> dict:
            return {"context_id": request_id_ctx.get("")}

        @app.get("/fail")
        async def _fail() -> None:
            raise RuntimeError("boom")

        client = TestClient(app, raise_server_exceptions=False)

        resp_a = client.get("/ok", headers={"x-request-id": "request-A"})
        assert resp_a.status_code == 200
        assert resp_a.json()["context_id"] == "request-A"
        assert resp_a.headers["x-request-id"] == "request-A"

        resp_b = client.get("/fail", headers={"x-request-id": "request-B"})
        assert resp_b.status_code == 500
        assert resp_b.json()["request_id"] == "request-B"

        resp_c = client.get("/ok", headers={"x-request-id": "request-C"})
        assert resp_c.status_code == 200
        assert resp_c.json()["context_id"] == "request-C"
        assert resp_c.headers["x-request-id"] == "request-C"

    @pytest.mark.anyio
    async def test_concurrent_isolation_with_exception(self) -> None:
        """A concurrent exception does not contaminate the successful request."""
        app = FastAPI()
        app.add_middleware(RequestIdMiddleware)
        register_error_handlers(app)

        @app.get("/slow-ok")
        async def _slow_ok() -> dict:
            await asyncio.sleep(0.05)
            return {"context_id": request_id_ctx.get("")}

        @app.get("/slow-fail")
        async def _slow_fail() -> None:
            await asyncio.sleep(0.02)
            raise RuntimeError("boom")

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            # ServerErrorMiddleware re-raises after sending the error response,
            # so the failing request propagates an exception through httpx.
            results = await asyncio.gather(
                client.get("/slow-ok", headers={"x-request-id": "conc-ok"}),
                client.get("/slow-fail", headers={"x-request-id": "conc-fail"}),
                return_exceptions=True,
            )

        ok_results = [r for r in results if isinstance(r, httpx.Response)]
        assert len(ok_results) == 1
        assert ok_results[0].status_code == 200
        assert ok_results[0].json()["context_id"] == "conc-ok"
