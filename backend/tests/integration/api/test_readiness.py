"""Tests for the readiness endpoint."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import providers as prov
from app.api.v1.router import api_v1_router
from app.domain.orbital.models import TLERecord
from app.infrastructure.cache import InMemoryTLECache


def _make_tle() -> TLERecord:
    return TLERecord(
        norad_id=25544,
        classification="U",
        intl_designator="98067A",
        epoch=datetime(2024, 2, 4, 12, 25, 16, tzinfo=UTC),
        mean_motion_dot=1.6717e-4,
        mean_motion_ddot=0.0,
        bstar=1.027e-4,
        ephemeris_type=0,
        element_set_number=999,
        inclination_deg=51.6402,
        raan_deg=33.4967,
        eccentricity=0.0004714,
        arg_perigee_deg=57.5411,
        mean_anomaly_deg=54.8444,
        mean_motion_rev_day=15.50023996,
        revolution_number=44056,
        line1="1 25544U 98067A   24035.51782528  .00016717  00000+0  10270-3 0  9996",
        line2="2 25544  51.6402  33.4967 0004714  57.5411  54.8444 15.50023996440569",
        name="ISS",
        source="test",
    )


class TestReadinessEndpoint:
    def test_ready_with_empty_cache(self) -> None:
        cache = InMemoryTLECache()
        app = FastAPI()
        app.dependency_overrides[prov.get_tle_cache] = lambda: cache
        app.include_router(api_v1_router, prefix="/api/v1")
        client = TestClient(app)

        resp = client.get("/api/v1/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["components"]["cache"]["entries"] == 0
        assert data["components"]["cache_populated"] is False

    def test_ready_with_populated_cache(self) -> None:
        cache = InMemoryTLECache()
        cache.put(_make_tle())
        app = FastAPI()
        app.dependency_overrides[prov.get_tle_cache] = lambda: cache
        app.include_router(api_v1_router, prefix="/api/v1")
        client = TestClient(app)

        resp = client.get("/api/v1/ready")
        data = resp.json()
        assert data["components"]["cache"]["entries"] == 1
        assert data["components"]["cache_populated"] is True

    def test_health_still_works(self) -> None:
        cache = InMemoryTLECache()
        app = FastAPI()
        app.dependency_overrides[prov.get_tle_cache] = lambda: cache
        app.include_router(api_v1_router, prefix="/api/v1")
        client = TestClient(app)

        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_ready_with_unavailable_cache(self) -> None:
        from unittest.mock import MagicMock

        broken_cache = MagicMock()
        broken_cache.size.side_effect = RuntimeError("cache broken")

        app = FastAPI()
        app.dependency_overrides[prov.get_tle_cache] = lambda: broken_cache
        app.include_router(api_v1_router, prefix="/api/v1")
        client = TestClient(app)

        resp = client.get("/api/v1/ready")
        assert resp.status_code == 503
        data = resp.json()
        assert data["status"] == "degraded"
        assert data["components"]["cache"]["status"] == "unavailable"
