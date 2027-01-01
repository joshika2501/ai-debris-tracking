"""Tests for TrustedHostMiddleware enforcement with allowed_hosts setting."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import Settings


def _make_app(allowed_hosts: list[str]) -> FastAPI:
    app = FastAPI()
    if allowed_hosts:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    @app.get("/test")
    async def _test() -> dict:
        return {"ok": True}

    return app


class TestTrustedHosts:
    def test_valid_host_allowed(self) -> None:
        app = _make_app(["testserver"])
        client = TestClient(app)
        resp = client.get("/test")
        assert resp.status_code == 200

    def test_invalid_host_rejected(self) -> None:
        app = _make_app(["only-this.com"])
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/test")
        assert resp.status_code == 400

    def test_wildcard_allows_subdomains(self) -> None:
        app = _make_app(["*.example.com"])
        client = TestClient(app, base_url="http://sub.example.com")
        resp = client.get("/test")
        assert resp.status_code == 200

    def test_no_hosts_allows_all(self) -> None:
        app = _make_app([])
        client = TestClient(app)
        resp = client.get("/test")
        assert resp.status_code == 200


class TestAllowedHostsSetting:
    def test_parse_empty(self) -> None:
        s = Settings(allowed_hosts="")
        assert s.get_allowed_hosts_list() == []

    def test_parse_single(self) -> None:
        s = Settings(allowed_hosts="example.com")
        assert s.get_allowed_hosts_list() == ["example.com"]

    def test_parse_multiple(self) -> None:
        s = Settings(allowed_hosts="a.com, b.com, c.com")
        assert s.get_allowed_hosts_list() == ["a.com", "b.com", "c.com"]

    def test_parse_whitespace_only(self) -> None:
        s = Settings(allowed_hosts="   ")
        assert s.get_allowed_hosts_list() == []
