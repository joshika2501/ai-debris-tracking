"""Tests for SGP4 orbital propagation.

Uses real historical TLEs with known epochs.  Propagating AT the TLE
epoch should return a position consistent with the orbital elements
(the satellite should be at the expected altitude for its orbit type).

ISS: LEO, ~420 km altitude, period ~92 minutes.
NORAD 40967: Sun-synchronous LEO, ~530 km altitude.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import PropagationError
from app.domain.orbital.models import CoordinateFrame, Vector3
from app.domain.orbital.propagation import (
    create_satellite,
    propagate_at,
    propagate_range,
)
from app.domain.orbital.tle import parse_tle
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    ISS_NORAD_ID,
    SAT40967_LINE1,
    SAT40967_LINE2,
)


def _iss_tle():
    return parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")


def _sat40967_tle():
    return parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")


def _vector_magnitude(v: Vector3) -> float:
    return math.sqrt(v.x**2 + v.y**2 + v.z**2)


class TestCreateSatellite:
    """sgp4 Satrec construction from TLE."""

    def test_creates_satellite_from_valid_tle(self) -> None:
        sat = create_satellite(_iss_tle())
        assert sat is not None

    def test_raises_on_invalid_tle_lines(self) -> None:
        from app.domain.orbital.models import TLERecord

        bad_tle = TLERecord(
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
        with pytest.raises(PropagationError):
            create_satellite(bad_tle)


class TestPropagateAt:
    """Single-timestamp propagation."""

    def test_propagate_iss_at_epoch(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)

        assert state.norad_id == ISS_NORAD_ID
        assert state.frame == CoordinateFrame.TEME
        assert state.position.units == "km"
        assert state.velocity.units == "km/s"

    def test_iss_altitude_at_epoch_is_leo(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        altitude = _vector_magnitude(state.position) - 6378.137
        assert 350.0 < altitude < 500.0, (
            f"ISS altitude {altitude:.1f} km is not in expected LEO range"
        )

    def test_sat40967_altitude_matches_elements(self) -> None:
        tle = _sat40967_tle()
        state = propagate_at(tle, tle.epoch)
        altitude = _vector_magnitude(state.position) - 6378.137
        assert 400.0 < altitude < 600.0, (
            f"NORAD 40967 altitude {altitude:.1f} km is not in expected range"
        )

    def test_velocity_magnitude_is_reasonable(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        speed = _vector_magnitude(state.velocity)
        assert 7.0 < speed < 8.0, f"ISS speed {speed:.2f} km/s outside LEO range"

    def test_epoch_age_at_epoch_is_zero(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        assert abs(state.tle_epoch_age_hours) < 0.01

    def test_epoch_age_one_day_later(self) -> None:
        tle = _iss_tle()
        later = tle.epoch + timedelta(days=1)
        state = propagate_at(tle, later)
        assert 23.9 < state.tle_epoch_age_hours < 24.1

    def test_naive_timestamp_treated_as_utc(self) -> None:
        tle = _iss_tle()
        naive = tle.epoch.replace(tzinfo=None)
        state = propagate_at(tle, naive)
        assert state.timestamp.tzinfo is not None

    def test_timestamp_preserved(self) -> None:
        tle = _iss_tle()
        ts = datetime(2024, 2, 5, 12, 0, 0, tzinfo=UTC)
        state = propagate_at(tle, ts)
        assert state.timestamp == ts


class TestPropagateRange:
    """Multi-timestamp propagation."""

    def test_propagate_range_returns_multiple_states(self) -> None:
        tle = _iss_tle()
        start = tle.epoch
        timestamps = [start + timedelta(minutes=i) for i in range(10)]
        states, errors = propagate_range(tle, timestamps)
        assert len(states) == 10
        assert len(errors) == 0

    def test_positions_change_over_time(self) -> None:
        tle = _iss_tle()
        start = tle.epoch
        timestamps = [start, start + timedelta(minutes=5)]
        states, _ = propagate_range(tle, timestamps)
        assert states[0].position.x != states[1].position.x

    def test_all_states_are_teme(self) -> None:
        tle = _iss_tle()
        timestamps = [tle.epoch + timedelta(minutes=i) for i in range(3)]
        states, _ = propagate_range(tle, timestamps)
        for state in states:
            assert state.frame == CoordinateFrame.TEME
