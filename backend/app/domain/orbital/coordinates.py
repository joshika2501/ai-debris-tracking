"""Coordinate frame transformations.

Converts between TEME (True Equator Mean Equinox) — the native output
frame of SGP4 — and geodetic coordinates (latitude, longitude, altitude
above the WGS-84 ellipsoid).

The transformation path is:

    TEME → PEF (pseudo Earth-fixed, via GMST rotation) → Geodetic

This simplified transformation ignores polar motion and nutation
corrections.  The resulting geodetic accuracy is within ~1 km, which
is well within the accuracy envelope of TLE/SGP4 predictions.

For applications requiring higher accuracy (e.g., ground station
pointing), a full IAU-2000/2006 transformation should be used instead.

All angles in this module use **radians** internally and **degrees**
in the public API, matching the convention in ``models.py``.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime

from app.domain.orbital.models import CoordinateFrame, GeodeticPosition, OrbitalState

_WGS84_A = 6378.137
_WGS84_F = 1.0 / 298.257223563
_WGS84_E2 = 2.0 * _WGS84_F - _WGS84_F**2

_TWO_PI = 2.0 * math.pi
_DEG_PER_RAD = 180.0 / math.pi


def greenwich_mean_sidereal_time(dt: datetime) -> float:
    """Compute GMST in radians for a UTC datetime.

    Uses the IAU 1982 expression for GMST as a function of UT1.
    TLE-level work does not distinguish UT1 from UTC (the difference
    is sub-second), so UTC is used directly.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)

    jd = _datetime_to_jd(dt)
    t_ut1 = (jd - 2451545.0) / 36525.0

    gmst_sec = (
        67310.54841
        + (876600.0 * 3600.0 + 8640184.812866) * t_ut1
        + 0.093104 * t_ut1**2
        - 6.2e-6 * t_ut1**3
    )

    gmst_rad = (gmst_sec % 86400.0) / 86400.0 * _TWO_PI
    if gmst_rad < 0:
        gmst_rad += _TWO_PI

    return gmst_rad


def _datetime_to_jd(dt: datetime) -> float:
    """Convert a datetime to Julian Date."""
    y = dt.year
    m = dt.month
    d = (
        dt.day
        + (dt.hour + (dt.minute + (dt.second + dt.microsecond * 1e-6) / 60.0) / 60.0)
        / 24.0
    )

    if m <= 2:
        y -= 1
        m += 12

    a = int(y / 100)
    b = 2 - a + int(a / 4)

    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def teme_to_geodetic(state: OrbitalState) -> GeodeticPosition:
    """Convert a TEME orbital state to geodetic coordinates.

    Rotates the TEME position vector by -GMST around the Z axis to
    get a pseudo Earth-fixed (PEF) position, then converts to geodetic
    latitude, longitude, and altitude above the WGS-84 ellipsoid.

    Raises ``ValueError`` if the input state is not in the TEME frame.
    """
    if state.frame != CoordinateFrame.TEME:
        raise ValueError(f"Expected TEME frame, got {state.frame.value}.")

    gmst = greenwich_mean_sidereal_time(state.timestamp)
    cos_g = math.cos(gmst)
    sin_g = math.sin(gmst)

    x_teme = state.position.x
    y_teme = state.position.y
    z_teme = state.position.z

    x_pef = cos_g * x_teme + sin_g * y_teme
    y_pef = -sin_g * x_teme + cos_g * y_teme
    z_pef = z_teme

    longitude_rad = math.atan2(y_pef, x_pef)

    p = math.sqrt(x_pef**2 + y_pef**2)

    latitude_rad = math.atan2(z_pef, p * (1.0 - _WGS84_E2))
    for _ in range(10):
        sin_lat = math.sin(latitude_rad)
        n = _WGS84_A / math.sqrt(1.0 - _WGS84_E2 * sin_lat**2)
        latitude_rad = math.atan2(z_pef + _WGS84_E2 * n * sin_lat, p)

    sin_lat = math.sin(latitude_rad)
    cos_lat = math.cos(latitude_rad)
    n = _WGS84_A / math.sqrt(1.0 - _WGS84_E2 * sin_lat**2)

    if abs(cos_lat) > 1e-10:
        altitude_km = p / cos_lat - n
    else:
        altitude_km = abs(z_pef) - n * (1.0 - _WGS84_E2)

    return GeodeticPosition(
        norad_id=state.norad_id,
        timestamp=state.timestamp,
        latitude_deg=latitude_rad * _DEG_PER_RAD,
        longitude_deg=longitude_rad * _DEG_PER_RAD,
        altitude_km=altitude_km,
        source=state.source,
        tle_epoch_age_hours=state.tle_epoch_age_hours,
    )
