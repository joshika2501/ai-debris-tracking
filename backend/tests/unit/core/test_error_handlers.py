"""Tests for the FastAPI error handler functions."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import register_error_handlers
from app.core.exceptions import (
    NotFoundError,
    ProviderError,
    TLEParseError,
)
from app.core.middleware import RequestIdMiddleware


def _make_app() -> FastAPI:
    """Build a minimal FastAPI app with error handlers registered."""
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)

    @app.get("/raise-provider")
    async def _raise_provider() -> None:
        raise ProviderError(
            "CelesTrak unreachable",
            context={"url": "https://celestrak.org"},
        )

    @app.get("/raise-not-found")
    async def _raise_not_found() -> None:
        raise NotFoundError("Object 99999 not in catalog")

    @app.get("/raise-tle-parse")
    async def _raise_tle_parse() -> None:
        raise TLEParseError("Checksum mismatch on line 1")

    @app.get("/raise-unhandled")
    async def _raise_unhandled() -> None:
        raise RuntimeError("unexpected crash")

    return app


_app = _make_app()
client = TestClient(_app)
client_no_raise = TestClient(_app, raise_server_exceptions=False)


class TestDebrisAIErrorHandler:
    """Application errors return structured JSON with correct status codes."""

    def test_provider_error_returns_502(self) -> None:
        resp = client.get("/raise-provider")
        assert resp.status_code == 502
        body = resp.json()
        assert body["error"] == "provider_error"
        assert "CelesTrak unreachable" in body["detail"]

    def test_not_found_returns_404(self) -> None:
        resp = client.get("/raise-not-found")
        assert resp.status_code == 404
        body = resp.json()
        assert body["error"] == "not_found"

    def test_tle_parse_returns_422(self) -> None:
        resp = client.get("/raise-tle-parse")
        assert resp.status_code == 422
        body = resp.json()
        assert body["error"] == "tle_parse_error"

    def test_internal_context_not_in_response(self) -> None:
        resp = client.get("/raise-provider")
        body = resp.json()
        assert "url" not in body
        assert "celestrak.org" not in body.get("detail", "")


class TestUnhandledErrorHandler:
    """Unexpected exceptions return 500 with a generic message."""

    def test_unhandled_returns_500(self) -> None:
        resp = client_no_raise.get("/raise-unhandled")
        assert resp.status_code == 500
        body = resp.json()
        assert body["error"] == "internal_error"

    def test_unhandled_hides_internal_detail(self) -> None:
        resp = client_no_raise.get("/raise-unhandled")
        body = resp.json()
        assert "unexpected crash" not in body["detail"]
        assert "RuntimeError" not in body["detail"]


class TestCorrelationIdInErrors:
    """Error responses include the request correlation ID."""

    def test_domain_error_includes_request_id(self) -> None:
        resp = client.get(
            "/raise-not-found",
            headers={"x-request-id": "trace-abc"},
        )
        body = resp.json()
        assert body["request_id"] == "trace-abc"

    def test_unhandled_error_includes_request_id(self) -> None:
        resp = client_no_raise.get(
            "/raise-unhandled",
            headers={"x-request-id": "trace-xyz"},
        )
        body = resp.json()
        assert body["request_id"] == "trace-xyz"

    def test_unhandled_error_logs_correlation_id(self) -> None:
        from unittest.mock import patch

        with patch("app.core.error_handlers.logger") as mock_logger:
            client_no_raise.get(
                "/raise-unhandled",
                headers={"x-request-id": "log-trace-123"},
            )

        mock_logger.exception.assert_called_once()
        call_kwargs = mock_logger.exception.call_args
        extra = call_kwargs.kwargs.get("extra", {})
        assert extra["extra_fields"]["request_id"] == "log-trace-123"
