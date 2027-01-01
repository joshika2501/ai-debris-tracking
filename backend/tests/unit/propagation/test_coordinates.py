"""Tests for coordinate frame transformations.

Verifies TEME → geodetic conversion using known ISS orbital
parameters.  ISS inclination is ~51.6°, so latitude should stay
within that bound.  Altitude should be in the LEO range (~400-430 km).
"""

from __future__ import annotations

import math
from datetime import UTC

from app.domain.orbital.coordinates import (
    greenwich_mean_sidereal_time,
    teme_to_geodetic,
)
from app.domain.orbital.models import CoordinateFrame
from app.domain.orbital.propagation import propagate_at
from app.domain.orbital.tle import parse_tle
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


class TestGMST:
    """GMST formula sanity checks."""

    def test_gmst_at_j2000_epoch(self) -> None:
        from datetime import datetime

        j2000 = datetime(2000, 1, 1, 12, 0, 0, tzinfo=UTC)
        gmst = greenwich_mean_sidereal_time(j2000)
        assert 0.0 <= gmst < 2 * math.pi

    def test_gmst_increases_over_a_day(self) -> None:
        from datetime import datetime, timedelta

        t1 = datetime(2024, 1, 1, 0, 0, 0, tzinfo=UTC)
        t2 = t1 + timedelta(hours=6)
        gmst1 = greenwich_mean_sidereal_time(t1)
        gmst2 = greenwich_mean_sidereal_time(t2)
        assert gmst1 != gmst2


class TestTEMEToGeodetic:
    """TEME → geodetic conversion on propagated states."""

    def test_iss_latitude_within_inclination(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        geo = teme_to_geodetic(state)
        assert abs(geo.latitude_deg) <= 52.0, (
            f"ISS latitude {geo.latitude_deg:.2f}° exceeds orbital inclination"
        )

    def test_iss_altitude_is_leo(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        geo = teme_to_geodetic(state)
        assert 350.0 < geo.altitude_km < 500.0, (
            f"ISS altitude {geo.altitude_km:.1f} km outside expected range"
        )

    def test_sat40967_altitude_matches_elements(self) -> None:
        tle = _sat40967_tle()
        state = propagate_at(tle, tle.epoch)
        geo = teme_to_geodetic(state)
        assert 400.0 < geo.altitude_km < 600.0, (
            f"NORAD 40967 altitude {geo.altitude_km:.1f} km outside expected range"
        )

    def test_longitude_in_range(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        geo = teme_to_geodetic(state)
        assert -180.0 <= geo.longitude_deg <= 180.0

    def test_geodetic_frame_label(self) -> None:
        tle = _iss_tle()
        state = propagate_at(tle, tle.epoch)
        geo = teme_to_geodetic(state)
        assert geo.frame == CoordinateFrame.GEODETIC
