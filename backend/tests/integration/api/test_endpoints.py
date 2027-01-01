"""Integration tests — hit real API endpoints via TestClient.

These tests create a fresh FastAPI app with the v1 router mounted,
inject a pre-populated cache, and verify HTTP responses.
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import providers as prov
from app.api.v1.router import api_v1_router
from app.domain.orbital.models import TLERecord
from app.domain.orbital.propagation import propagate_at as real_propagate_at
from app.infrastructure.cache import InMemoryTLECache

ISS_LINE1 = "1 25544U 98067A   24035.51782528  .00016717  00000+0  10270-3 0  9996"
ISS_LINE2 = "2 25544  51.6402  33.4967 0004714  57.5411  54.8444 15.50023996440569"
SAT40967_LINE1 = "1 40967U 15058A   24034.84663889  .00000023  00000+0  00000+0 0  9993"
SAT40967_LINE2 = "2 40967  97.4352  94.2662 0001427  92.1522 268.0021 15.24500524473531"


def _make_tle(norad_id: int, name: str, line1: str, line2: str) -> TLERecord:
    return TLERecord(
        norad_id=norad_id,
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
        line1=line1,
        line2=line2,
        name=name,
        source="test",
        retrieved_at=datetime(2024, 2, 4, 12, 30, 0, tzinfo=UTC),
    )


@pytest.fixture()
def app_with_cache() -> tuple[FastAPI, InMemoryTLECache]:
    """Create a test app with the v1 router and an empty cache."""
    cache = InMemoryTLECache(ttl_seconds=3600)

    app = FastAPI()
    app.dependency_overrides[prov.get_tle_cache] = lambda: cache
    app.include_router(api_v1_router, prefix="/api/v1")

    return app, cache


@pytest.fixture()
def empty_client(app_with_cache: tuple[FastAPI, InMemoryTLECache]) -> TestClient:
    app, _ = app_with_cache
    return TestClient(app)


@pytest.fixture()
def populated_client(
    app_with_cache: tuple[FastAPI, InMemoryTLECache],
) -> TestClient:
    app, cache = app_with_cache
    cache.put(_make_tle(25544, "ISS", ISS_LINE1, ISS_LINE2))
    cache.put(_make_tle(40967, "NORAD 40967", SAT40967_LINE1, SAT40967_LINE2))
    return TestClient(app)


class TestHealthEndpoint:
    def test_health_ok(self, empty_client: TestClient) -> None:
        resp = empty_client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"


class TestTrackingEndpoint:
    def test_empty_cache_returns_empty_list(self, empty_client: TestClient) -> None:
        resp = empty_client.get("/api/v1/tracking")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["totalObjects"] == 0
        assert data["objects"] == []

    def test_populated_cache_returns_objects(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/tracking")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["totalObjects"] == 2
        assert len(data["objects"]) == 2
        norad_ids = {o["noradId"] for o in data["objects"]}
        assert norad_ids == {25544, 40967}

    def test_tracking_object_has_geodetic(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/tracking")
        data = resp.json()
        for obj in data["objects"]:
            assert "latitudeDeg" in obj
            assert "longitudeDeg" in obj
            assert "altitudeKm" in obj

    def test_tracking_object_has_orbital_elements(
        self, populated_client: TestClient
    ) -> None:
        resp = populated_client.get("/api/v1/tracking")
        data = resp.json()
        obj = data["objects"][0]
        assert "inclinationDeg" in obj
        assert "eccentricity" in obj
        assert "meanMotionRevDay" in obj
        assert "epoch" in obj
        assert "source" in obj


class TestPropagationEndpoint:
    def test_empty_cache(self, empty_client: TestClient) -> None:
        resp = empty_client.get("/api/v1/propagation")
        assert resp.status_code == 200
        data = resp.json()
        assert data["positions"] == []

    def test_propagate_all(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/propagation")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["positions"]) == 2

    def test_propagate_by_norad_id(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/propagation?noradId=25544")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["positions"]) == 1
        assert data["positions"][0]["noradId"] == 25544

    def test_propagate_unknown_norad_id(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/propagation?noradId=99999")
        assert resp.status_code == 200
        data = resp.json()
        assert data["positions"] == []

    def test_position_has_vectors(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/propagation?noradId=25544")
        data = resp.json()
        pos = data["positions"][0]
        assert "positionKm" in pos
        assert "x" in pos["positionKm"]
        assert "velocityKmS" in pos
        assert "x" in pos["velocityKmS"]

    def test_propagate_with_timestamp(self, populated_client: TestClient) -> None:
        resp = populated_client.get(
            "/api/v1/propagation?timestamp=2024-02-04T12:30:00%2B00:00"
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["positions"]) == 2


class TestConjunctionsEndpoint:
    def test_empty_cache(self, empty_client: TestClient) -> None:
        resp = empty_client.get("/api/v1/conjunctions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["totalEvents"] == 0
        assert data["events"] == []

    def test_single_object_no_pairs(self, app_with_cache: tuple) -> None:
        app, cache = app_with_cache
        cache.put(_make_tle(25544, "ISS", ISS_LINE1, ISS_LINE2))
        client = TestClient(app)
        resp = client.get("/api/v1/conjunctions")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["screenedPairs"] == 0

    def test_conjunction_response_shape(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/conjunctions?hours=1")
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "events" in data
        assert "totalEvents" in data["summary"]
        assert "screenedPairs" in data["summary"]
        assert data["summary"]["screenedPairs"] >= 1


class TestRiskEndpoint:
    def test_empty_cache(self, empty_client: TestClient) -> None:
        resp = empty_client.get("/api/v1/risk")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["totalAssessed"] == 0
        assert data["summary"]["methodologyVersion"] == "geometric-v1.0.0"

    def test_risk_response_shape(self, populated_client: TestClient) -> None:
        resp = populated_client.get("/api/v1/risk?hours=1")
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "assessments" in data
        assert "methodologyVersion" in data["summary"]

    def test_collision_probability_always_null(
        self, populated_client: TestClient
    ) -> None:
        resp = populated_client.get("/api/v1/risk?hours=1")
        data = resp.json()
        for a in data["assessments"]:
            assert a["collisionProbability"] is None


class TestIngestionEndpoint:
    def test_idle_status(self, empty_client: TestClient) -> None:
        resp = empty_client.get("/api/v1/ingestion")
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["status"] == "idle"
        assert data["records"] == []


# -- Tracking Timestamp Tests (A2 Remediation) --------------------------------


class TestTrackingTimestamp:
    """Verify the tracking endpoint propagates all TLEs to a single 'now'."""

    def test_all_objects_propagated_to_same_timestamp(
        self, app_with_cache: tuple[FastAPI, InMemoryTLECache]
    ) -> None:
        app, cache = app_with_cache
        cache.put(_make_tle(25544, "ISS", ISS_LINE1, ISS_LINE2))
        cache.put(_make_tle(40967, "NORAD 40967", SAT40967_LINE1, SAT40967_LINE2))
        client = TestClient(app)

        captured: list[datetime] = []

        def spy(tle, dt):
            captured.append(dt)
            return real_propagate_at(tle, dt)

        with patch("app.api.v1.tracking.propagate_at", side_effect=spy):
            resp = client.get("/api/v1/tracking")

        assert resp.status_code == 200
        assert len(captured) == 2
        assert captured[0] == captured[1]

    def test_propagation_timestamp_is_approximately_now(
        self, app_with_cache: tuple[FastAPI, InMemoryTLECache]
    ) -> None:
        app, cache = app_with_cache
        cache.put(_make_tle(25544, "ISS", ISS_LINE1, ISS_LINE2))
        client = TestClient(app)

        captured: list[datetime] = []

        def spy(tle, dt):
            captured.append(dt)
            return real_propagate_at(tle, dt)

        before = datetime.now(UTC)
        with patch("app.api.v1.tracking.propagate_at", side_effect=spy):
            resp = client.get("/api/v1/tracking")
        after = datetime.now(UTC)

        assert resp.status_code == 200
        assert len(captured) == 1
        assert before <= captured[0] <= after

    def test_returns_geodetic_for_valid_tles(
        self, app_with_cache: tuple[FastAPI, InMemoryTLECache]
    ) -> None:
        app, cache = app_with_cache
        cache.put(_make_tle(25544, "ISS", ISS_LINE1, ISS_LINE2))
        client = TestClient(app)

        near_epoch = datetime(2024, 2, 4, 12, 30, 0, tzinfo=UTC)
        with patch("app.api.v1.tracking._utc_now", return_value=near_epoch):
            resp = client.get("/api/v1/tracking")

        data = resp.json()
        obj = data["objects"][0]
        assert obj["latitudeDeg"] is not None
        assert obj["longitudeDeg"] is not None
        assert obj["altitudeKm"] is not None

    def test_graceful_degradation_on_propagation_error(
        self, app_with_cache: tuple[FastAPI, InMemoryTLECache]
    ) -> None:
        app, cache = app_with_cache
        cache.put(_make_tle(25544, "ISS", ISS_LINE1, ISS_LINE2))
        client = TestClient(app)

        with patch(
            "app.api.v1.tracking.propagate_at",
            side_effect=ValueError("SGP4 error"),
        ):
            resp = client.get("/api/v1/tracking")

        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["totalObjects"] == 1
        obj = data["objects"][0]
        assert obj["latitudeDeg"] is None
        assert obj["longitudeDeg"] is None
        assert obj["altitudeKm"] is None
