"""Integration tests for the fully-assembled application.

``app`` is the ASGI entry point (outer CORSMiddleware → RequestIdMiddleware
wrapping the FastAPI instance).  ``inner_app`` is the FastAPI instance that
owns routes, error handlers, lifespan, and the OpenAPI schema.

These tests exercise the complete middleware stack:

    CORS → RequestId → ServerError → ContentSizeLimit → ExceptionMiddleware → App

Tests that need error-triggering routes use a **dedicated test composition**
built by ``_build_test_composition``.  It mirrors the production outer
wrapping (same middleware classes, same error handlers, same config) but on
a separate FastAPI instance so the production ``inner_app`` is never
mutated.  Structural and routing tests still reference the production
``app`` / ``inner_app`` directly.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.error_handlers import register_error_handlers
from app.core.exceptions import NotFoundError
from app.core.lifespan import lifespan
from app.core.middleware import ContentSizeLimitMiddleware, RequestIdMiddleware
from app.main import app, inner_app

# ---------------------------------------------------------------------------
# Test application composition
#
# Mirrors the production middleware chain on a separate FastAPI instance.
# Test-only routes are added here, keeping the production inner_app clean.
# ---------------------------------------------------------------------------

def _build_test_composition() -> tuple[CORSMiddleware, FastAPI]:
    """Build an app with the production middleware chain plus test routes."""
    settings = get_settings()

    test_inner = FastAPI(title="Debris AI API (test)", version="0.1.0")

    test_inner.add_middleware(
        ContentSizeLimitMiddleware,
        max_bytes=settings.max_request_body_bytes,
    )

    register_error_handlers(test_inner)
    test_inner.include_router(api_v1_router, prefix="/api/v1")

    @test_inner.get("/", tags=["root"])
    async def _root() -> dict[str, str]:
        return {
            "service": "Debris AI API",
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    @test_inner.get("/_test/crash", include_in_schema=False)
    async def _crash() -> None:
        raise RuntimeError("secret internal trace")

    @test_inner.get("/_test/not-found", include_in_schema=False)
    async def _not_found() -> None:
        raise NotFoundError("Object 99999 not found")

    test_app = CORSMiddleware(
        RequestIdMiddleware(test_inner),
        allow_origins=settings.get_cors_list(),
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )

    return test_app, test_inner


_test_app, _test_inner = _build_test_composition()


# ---------------------------------------------------------------------------
# Shared constants and fixtures
# ---------------------------------------------------------------------------

_ALLOWED_ORIGIN = "http://localhost:8000"
_DISALLOWED_ORIGIN = "http://evil.example.com"


@pytest.fixture()
def client() -> TestClient:
    """Client backed by the test composition (has test-only routes)."""
    return TestClient(_test_app, raise_server_exceptions=False)


# -- 1. Root endpoint ---------------------------------------------------------


class TestRootEndpoint:
    def test_root_returns_service_metadata(self, client: TestClient) -> None:
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert data["service"] == "Debris AI API"
        assert data["health"] == "/api/v1/health"


# -- 2-3. Health and readiness ------------------------------------------------


class TestHealthAndReady:
    def test_health_ok(self, client: TestClient) -> None:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "debris-ai-api"

    def test_ready_returns_200(self, client: TestClient) -> None:
        resp = client.get("/api/v1/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "components" in data


# -- 4. All v1 routes reachable -----------------------------------------------


class TestRouteReachability:
    def test_tracking_reachable(self, client: TestClient) -> None:
        resp = client.get("/api/v1/tracking")
        assert resp.status_code == 200

    def test_propagation_reachable(self, client: TestClient) -> None:
        resp = client.get("/api/v1/propagation")
        assert resp.status_code == 200

    def test_conjunctions_reachable(self, client: TestClient) -> None:
        resp = client.get("/api/v1/conjunctions")
        assert resp.status_code == 200

    def test_risk_reachable(self, client: TestClient) -> None:
        resp = client.get("/api/v1/risk")
        assert resp.status_code == 200

    def test_ingestion_reachable(self, client: TestClient) -> None:
        resp = client.get("/api/v1/ingestion")
        assert resp.status_code == 200


# -- 5. Route uniqueness (production inner_app) --------------------------------


def _count_routes(routes: list, *, path: str, method: str = "GET") -> int:
    """Walk the route tree and count routes matching *path* and *method*.

    Uses exact path comparison, not suffix matching.

    Handles Starlette 1.11+ ``_IncludedRouter`` objects (via
    ``original_router.routes``) and plain ``routes`` containers.
    """
    count = 0
    for r in routes:
        if hasattr(r, "original_router"):
            count += _count_routes(
                r.original_router.routes, path=path, method=method
            )
        elif hasattr(r, "routes"):
            count += _count_routes(r.routes, path=path, method=method)
        else:
            r_path = getattr(r, "path", "")
            r_methods = getattr(r, "methods", set())
            if r_path == path and method in r_methods:
                count += 1
    return count


class TestNoDuplicateRoutes:
    def test_health_registered_once(self) -> None:
        count = _count_routes(list(inner_app.routes), path="/health")
        assert count == 1, f"Expected 1 health GET route, found {count}"

    def test_ready_registered_once(self) -> None:
        count = _count_routes(list(inner_app.routes), path="/ready")
        assert count == 1, f"Expected 1 ready GET route, found {count}"


class TestRouteWalkerIsolation:
    """Verify _count_routes correctness on synthetic route trees."""

    def test_detects_duplicates(self) -> None:
        router = APIRouter()
        router.add_api_route("/health", lambda: None, methods=["GET"])
        router.add_api_route("/health", lambda: None, methods=["GET"])
        assert _count_routes(list(router.routes), path="/health") == 2

    def test_ignores_different_methods(self) -> None:
        router = APIRouter()
        router.add_api_route("/health", lambda: None, methods=["GET"])
        router.add_api_route("/health", lambda: None, methods=["POST"])
        assert _count_routes(list(router.routes), path="/health") == 1

    def test_exact_path_no_suffix_match(self) -> None:
        router = APIRouter()
        router.add_api_route("/health", lambda: None, methods=["GET"])
        router.add_api_route("/sub/health", lambda: None, methods=["GET"])
        assert _count_routes(list(router.routes), path="/health") == 1

    def test_nested_router_traversal(self) -> None:
        child = APIRouter()
        child.add_api_route("/health", lambda: None, methods=["GET"])
        parent = APIRouter()
        parent.include_router(child)
        assert _count_routes(list(parent.routes), path="/health") == 1


# -- 6-8. Request ID middleware ------------------------------------------------


class TestRequestIdHeaders:
    def test_request_id_generated(self, client: TestClient) -> None:
        resp = client.get("/api/v1/health")
        assert "x-request-id" in resp.headers
        rid = resp.headers["x-request-id"]
        assert len(rid) == 32
        int(rid, 16)

    def test_response_time_header(self, client: TestClient) -> None:
        resp = client.get("/api/v1/health")
        assert "x-response-time-ms" in resp.headers
        ms = float(resp.headers["x-response-time-ms"])
        assert ms >= 0

    def test_valid_request_id_echoed(self, client: TestClient) -> None:
        resp = client.get(
            "/api/v1/health", headers={"x-request-id": "my-trace-42"}
        )
        assert resp.headers["x-request-id"] == "my-trace-42"

    def test_invalid_request_id_replaced(self, client: TestClient) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={"x-request-id": "bad<script>id"},
        )
        rid = resp.headers["x-request-id"]
        assert rid != "bad<script>id"
        assert len(rid) == 32


# -- 9. Content size limit (413) -----------------------------------------------


class TestContentSizeLimit:
    def test_oversized_body_returns_413(self, client: TestClient) -> None:
        oversized = b"x" * (1_048_576 + 1)
        resp = client.post(
            "/api/v1/health",
            content=oversized,
            headers={"content-type": "application/octet-stream"},
        )
        assert resp.status_code in (405, 413)
        if resp.status_code == 413:
            data = resp.json()
            assert data["error"] == "request_too_large"

    def test_oversized_content_length_rejected_eagerly(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={"content-length": "99999999"},
        )
        assert resp.status_code == 413
        data = resp.json()
        assert data["error"] == "request_too_large"


# -- 10-11. Error handler integration -----------------------------------------


class TestErrorHandlers:
    def test_debris_ai_error_structured_response(
        self, client: TestClient
    ) -> None:
        """DebrisAIError on the real app → structured JSON with request_id."""
        resp = client.get(
            "/_test/not-found", headers={"x-request-id": "err-trace-1"}
        )
        assert resp.status_code == 404
        body = resp.json()
        assert body["error"] == "not_found"
        assert body["detail"] == "Object 99999 not found"
        assert body["request_id"] == "err-trace-1"

    def test_generic_500_hides_internal_details(
        self, client: TestClient
    ) -> None:
        """Unhandled RuntimeError → sanitised 500, no internal leak."""
        resp = client.get("/_test/crash")
        assert resp.status_code == 500
        body = resp.json()
        assert body["error"] == "internal_error"
        assert "secret" not in body["detail"]
        assert "RuntimeError" not in body["detail"]


# -- 12-14. CORS integration --------------------------------------------------


class TestCORSIntegration:
    """CORS on the test composition (outer CORSMiddleware → RequestId → FastAPI)."""

    def test_cors_preflight_succeeds(self, client: TestClient) -> None:
        resp = client.options(
            "/api/v1/health",
            headers={
                "origin": _ALLOWED_ORIGIN,
                "access-control-request-method": "GET",
            },
        )
        assert resp.status_code == 200
        assert (
            resp.headers.get("access-control-allow-origin") == _ALLOWED_ORIGIN
        )

    def test_cors_headers_on_normal_response(self, client: TestClient) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={"origin": _ALLOWED_ORIGIN},
        )
        assert resp.status_code == 200
        assert (
            resp.headers.get("access-control-allow-origin") == _ALLOWED_ORIGIN
        )

    def test_debris_ai_error_has_cors_headers(
        self, client: TestClient
    ) -> None:
        """DebrisAIError (404) from allowed origin → CORS header present."""
        resp = client.get(
            "/_test/not-found", headers={"origin": _ALLOWED_ORIGIN}
        )
        assert resp.status_code == 404
        assert (
            resp.headers.get("access-control-allow-origin") == _ALLOWED_ORIGIN
        )

    def test_generic_500_has_cors_headers(self, client: TestClient) -> None:
        """Generic 500 from allowed origin → CORS header present.

        This works because CORS wraps the entire FastAPI application
        externally, including ``ServerErrorMiddleware`` where FastAPI
        routes ``Exception`` handlers.
        """
        resp = client.get(
            "/_test/crash", headers={"origin": _ALLOWED_ORIGIN}
        )
        assert resp.status_code == 500
        assert (
            resp.headers.get("access-control-allow-origin") == _ALLOWED_ORIGIN
        )
        body = resp.json()
        assert body["error"] == "internal_error"
        assert "secret" not in body["detail"]

    def test_disallowed_origin_no_cors_header(
        self, client: TestClient
    ) -> None:
        """Disallowed origin on 500 → no Access-Control-Allow-Origin."""
        resp = client.get(
            "/_test/crash", headers={"origin": _DISALLOWED_ORIGIN}
        )
        assert resp.status_code == 500
        assert "access-control-allow-origin" not in resp.headers


# -- 15-16. Lifespan startup/shutdown -----------------------------------------


class TestLifespanIntegration:
    @pytest.mark.anyio
    async def test_lifespan_startup_and_shutdown(self) -> None:
        with (
            patch(
                "app.infrastructure.persistence.database.init_engine"
            ) as mock_init,
            patch(
                "app.infrastructure.persistence.database.dispose_engine",
                new_callable=AsyncMock,
            ) as mock_dispose,
            patch(
                "app.api.v1.providers.close_providers",
                new_callable=AsyncMock,
            ) as mock_close,
            patch("app.core.lifespan.setup_logging"),
        ):
            test_app = FastAPI(lifespan=lifespan)

            async with test_app.router.lifespan_context(test_app):
                mock_init.assert_called_once()

            mock_close.assert_called_once()
            mock_dispose.assert_called_once()

    @pytest.mark.anyio
    async def test_provider_cleanup_error_does_not_prevent_db_cleanup(
        self,
    ) -> None:
        with (
            patch("app.infrastructure.persistence.database.init_engine"),
            patch(
                "app.infrastructure.persistence.database.dispose_engine",
                new_callable=AsyncMock,
            ) as mock_dispose,
            patch(
                "app.api.v1.providers.close_providers",
                new_callable=AsyncMock,
                side_effect=RuntimeError("provider close failed"),
            ),
            patch("app.core.lifespan.setup_logging"),
        ):
            test_app = FastAPI(lifespan=lifespan)

            async with test_app.router.lifespan_context(test_app):
                pass

            mock_dispose.assert_called_once()


# -- Middleware ordering regression tests -------------------------------------


class TestMiddlewareOrdering:
    """Verify the outer CORS → RequestId → ServerError → ContentSizeLimit
    ordering on the test composition.
    """

    def test_oversized_from_allowed_origin_gets_cors(
        self, client: TestClient
    ) -> None:
        """413 from ContentSizeLimitMiddleware + allowed origin → CORS."""
        resp = client.get(
            "/api/v1/health",
            headers={
                "content-length": "99999999",
                "origin": _ALLOWED_ORIGIN,
            },
        )
        assert resp.status_code == 413
        assert (
            resp.headers.get("access-control-allow-origin") == _ALLOWED_ORIGIN
        )

    def test_oversized_from_disallowed_origin_no_cors(
        self, client: TestClient
    ) -> None:
        """413 + disallowed origin → no CORS header."""
        resp = client.get(
            "/api/v1/health",
            headers={
                "content-length": "99999999",
                "origin": _DISALLOWED_ORIGIN,
            },
        )
        assert resp.status_code == 413
        assert "access-control-allow-origin" not in resp.headers

    def test_cors_preflight_still_works(self, client: TestClient) -> None:
        resp = client.options(
            "/api/v1/health",
            headers={
                "origin": _ALLOWED_ORIGIN,
                "access-control-request-method": "GET",
            },
        )
        assert resp.status_code == 200
        assert (
            resp.headers.get("access-control-allow-origin") == _ALLOWED_ORIGIN
        )

    def test_normal_request_has_request_id_and_timing(
        self, client: TestClient
    ) -> None:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        rid = resp.headers.get("x-request-id", "")
        assert len(rid) == 32
        int(rid, 16)
        ms = float(resp.headers["x-response-time-ms"])
        assert ms >= 0


# -- Response header regression matrix ----------------------------------------


class TestResponseHeaderMatrix:
    """Every response type must carry X-Request-ID, X-Response-Time-Ms, and
    (for allowed origins) Access-Control-Allow-Origin.

    Categories:
      A — Normal 200
      B — DebrisAIError (404)
      C — Generic 500
      D — 413 (ContentSizeLimitMiddleware)
      E — Disallowed origin (all error types)
      F — Body/header request_id consistency
    """

    # -- A: Normal 200 -------------------------------------------------------

    def test_normal_200_all_headers(self, client: TestClient) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={"origin": _ALLOWED_ORIGIN, "x-request-id": "trace-200"},
        )
        assert resp.status_code == 200
        assert resp.headers["x-request-id"] == "trace-200"
        assert float(resp.headers["x-response-time-ms"]) >= 0
        assert (
            resp.headers["access-control-allow-origin"] == _ALLOWED_ORIGIN
        )

    # -- B: DebrisAIError 404 ------------------------------------------------

    def test_debris_ai_error_all_headers(self, client: TestClient) -> None:
        resp = client.get(
            "/_test/not-found",
            headers={"origin": _ALLOWED_ORIGIN, "x-request-id": "trace-404"},
        )
        assert resp.status_code == 404
        assert resp.headers["x-request-id"] == "trace-404"
        assert float(resp.headers["x-response-time-ms"]) >= 0
        assert (
            resp.headers["access-control-allow-origin"] == _ALLOWED_ORIGIN
        )

    def test_debris_ai_error_body_header_match(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/_test/not-found",
            headers={"x-request-id": "trace-404-match"},
        )
        assert resp.status_code == 404
        assert resp.headers["x-request-id"] == "trace-404-match"
        assert resp.json()["request_id"] == "trace-404-match"

    # -- C: Generic 500 ------------------------------------------------------

    def test_generic_500_all_headers(self, client: TestClient) -> None:
        resp = client.get(
            "/_test/crash",
            headers={"origin": _ALLOWED_ORIGIN, "x-request-id": "trace-500"},
        )
        assert resp.status_code == 500
        assert resp.headers["x-request-id"] == "trace-500"
        assert float(resp.headers["x-response-time-ms"]) >= 0
        assert (
            resp.headers["access-control-allow-origin"] == _ALLOWED_ORIGIN
        )

    def test_generic_500_body_header_match(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/_test/crash",
            headers={"x-request-id": "trace-500-match"},
        )
        assert resp.status_code == 500
        assert resp.headers["x-request-id"] == "trace-500-match"
        assert resp.json()["request_id"] == "trace-500-match"

    def test_generic_500_no_internal_leak(self, client: TestClient) -> None:
        resp = client.get("/_test/crash")
        assert resp.status_code == 500
        body = resp.json()
        assert body["error"] == "internal_error"
        assert "secret" not in body["detail"]
        assert "RuntimeError" not in body["detail"]
        assert "trace" not in body["detail"].lower()

    # -- D: 413 (ContentSizeLimitMiddleware) ---------------------------------

    def test_413_all_headers(self, client: TestClient) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={
                "content-length": "99999999",
                "origin": _ALLOWED_ORIGIN,
                "x-request-id": "trace-413",
            },
        )
        assert resp.status_code == 413
        assert resp.headers["x-request-id"] == "trace-413"
        assert float(resp.headers["x-response-time-ms"]) >= 0
        assert (
            resp.headers["access-control-allow-origin"] == _ALLOWED_ORIGIN
        )

    # -- E: Disallowed origin ------------------------------------------------

    def test_disallowed_origin_200_no_cors(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={"origin": _DISALLOWED_ORIGIN},
        )
        assert resp.status_code == 200
        assert "x-request-id" in resp.headers
        assert "x-response-time-ms" in resp.headers
        assert "access-control-allow-origin" not in resp.headers

    def test_disallowed_origin_404_no_cors(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/_test/not-found",
            headers={"origin": _DISALLOWED_ORIGIN},
        )
        assert resp.status_code == 404
        assert "x-request-id" in resp.headers
        assert "x-response-time-ms" in resp.headers
        assert "access-control-allow-origin" not in resp.headers

    def test_disallowed_origin_500_no_cors(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/_test/crash",
            headers={"origin": _DISALLOWED_ORIGIN},
        )
        assert resp.status_code == 500
        assert "x-request-id" in resp.headers
        assert "x-response-time-ms" in resp.headers
        assert "access-control-allow-origin" not in resp.headers

    def test_disallowed_origin_413_no_cors(
        self, client: TestClient
    ) -> None:
        resp = client.get(
            "/api/v1/health",
            headers={
                "content-length": "99999999",
                "origin": _DISALLOWED_ORIGIN,
            },
        )
        assert resp.status_code == 413
        assert "x-request-id" in resp.headers
        assert "x-response-time-ms" in resp.headers
        assert "access-control-allow-origin" not in resp.headers


# -- Middleware stack composition (production app) -----------------------------


class TestMiddlewareStackComposition:
    """Verify the outer wrapping types in the actual production ``app``.

    This catches accidental reordering of the ASGI wrapper chain in main.py.
    """

    def test_outermost_is_cors(self) -> None:
        assert isinstance(app, CORSMiddleware)

    def test_cors_wraps_request_id(self) -> None:
        assert isinstance(app.app, RequestIdMiddleware)

    def test_request_id_wraps_fastapi(self) -> None:
        assert isinstance(app.app.app, FastAPI)
        assert app.app.app is inner_app


# -- Production inner_app is clean --------------------------------------------


class TestProductionAppIsolation:
    """Verify the production inner_app has no test-only routes."""

    def test_no_test_crash_route(self) -> None:
        count = _count_routes(list(inner_app.routes), path="/_test/crash")
        assert count == 0, "/_test/crash must not exist on production inner_app"

    def test_no_test_not_found_route(self) -> None:
        count = _count_routes(
            list(inner_app.routes), path="/_test/not-found"
        )
        assert count == 0, (
            "/_test/not-found must not exist on production inner_app"
        )
