"""Tests for the propagation service layer."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.domain.orbital.models import CoordinateFrame
from app.domain.orbital.tle import parse_tle
from app.services.propagation.service import PropagationService
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    SAT40967_LINE1,
    SAT40967_LINE2,
)


def _iss_tle():
    return parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")


def _sat40967_tle():
    return parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")


class TestPropagationServiceSingle:
    """Single-timestamp propagation via service."""

    def test_propagate_returns_state_and_geodetic(self) -> None:
        service = PropagationService()
        tle = _iss_tle()
        state, geodetic = service.propagate_single(tle, tle.epoch)

        assert state is not None
        assert state.frame == CoordinateFrame.TEME
        assert geodetic is not None
        assert geodetic.frame == CoordinateFrame.GEODETIC

    def test_propagate_without_geodetic(self) -> None:
        service = PropagationService()
        tle = _iss_tle()
        state, geodetic = service.propagate_single(
            tle, tle.epoch, include_geodetic=False
        )

        assert state is not None
        assert geodetic is None

    def test_naive_timestamp_handled(self) -> None:
        service = PropagationService()
        tle = _iss_tle()
        naive_ts = tle.epoch.replace(tzinfo=None)
        state, _ = service.propagate_single(tle, naive_ts)
        assert state.timestamp.tzinfo is not None


class TestPropagationServiceRange:
    """Multi-timestamp propagation over a time range."""

    def test_propagate_range_returns_multiple_points(self) -> None:
        service = PropagationService()
        tle = _iss_tle()
        start = tle.epoch
        end = start + timedelta(minutes=10)

        result = service.propagate_over_range(tle, start, end, step_minutes=1.0)

        assert result.propagated_count == 10
        assert result.failed_count == 0
        assert len(result.states) == 10
        assert len(result.geodetic) == 10

    def test_propagate_range_without_geodetic(self) -> None:
        service = PropagationService()
        tle = _iss_tle()
        start = tle.epoch
        end = start + timedelta(minutes=5)

        result = service.propagate_over_range(
            tle, start, end, step_minutes=1.0, include_geodetic=False
        )

        assert result.propagated_count == 5
        assert len(result.geodetic) == 0

    def test_positions_differ_between_steps(self) -> None:
        service = PropagationService()
        tle = _iss_tle()
        start = tle.epoch
        end = start + timedelta(minutes=5)

        result = service.propagate_over_range(tle, start, end, step_minutes=1.0)

        assert result.states[0].position.x != result.states[4].position.x


class TestPropagationServiceBatch:
    """Multi-object propagation at a single timestamp."""

    def test_propagate_batch_multiple_objects(self) -> None:
        service = PropagationService()
        tles = [_iss_tle(), _sat40967_tle()]
        ts = datetime(2024, 2, 4, 12, 0, 0, tzinfo=UTC)

        result = service.propagate_batch(tles, ts)

        assert result.propagated_count == 2
        assert result.failed_count == 0
        assert len(result.states) == 2
        assert len(result.geodetic) == 2

    def test_batch_failure_does_not_stop_others(self) -> None:
        from app.domain.orbital.models import TLERecord

        good = _iss_tle()
        bad = TLERecord(
            norad_id=0,
            classification="U",
            intl_designator="",
            epoch=datetime.now(UTC),
            mean_motion_dot=0,
            mean_motion_ddot=0,
            bstar=0,
            ephemeris_type=0,
            element_set_number=0,
            inclination_deg=0,
            raan_deg=0,
            eccentricity=0,
            arg_perigee_deg=0,
            mean_anomaly_deg=0,
            mean_motion_rev_day=0,
            revolution_number=0,
            line1="INVALID" * 10,
            line2="INVALID" * 10,
        )
        service = PropagationService()
        ts = datetime(2024, 2, 4, 12, 0, 0, tzinfo=UTC)

        result = service.propagate_batch([good, bad], ts)

        assert result.propagated_count == 1
        assert result.failed_count == 1
