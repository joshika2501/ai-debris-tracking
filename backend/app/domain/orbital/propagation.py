"""SGP4 orbital propagation.

Wraps the ``sgp4`` library to propagate validated TLE records to
specific UTC timestamps.  Returns typed ``OrbitalState`` objects
in the TEME (True Equator Mean Equinox) reference frame.

TEME is the native output frame of the SGP4 propagator.  It is
**not** an Earth-fixed frame and must not be interpreted as
geographic coordinates.  Use ``coordinates.teme_to_geodetic`` for
latitude/longitude/altitude conversion.

Accuracy limitations:
    SGP4 with TLE mean elements is accurate to roughly 1 km at
    epoch, degrading by approximately 1–3 km per day depending on
    atmospheric drag and solar activity.  Beyond 7 days from epoch
    the results should be treated with caution; beyond 14 days
    they are unreliable for conjunction screening.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sgp4.api import Satrec, jday

from app.core.exceptions import PropagationError
from app.domain.orbital.models import (
    CoordinateFrame,
    OrbitalState,
    TLERecord,
    Vector3,
)
from app.domain.orbital.models import PropagationError as PropagationErrorRecord

_SGP4_ERROR_MESSAGES: dict[int, str] = {
    1: "Mean elements: eccentricity >= 1.0 or < -0.001",
    2: "Mean motion less than 0.0",
    3: "Perturbation elements: eccentricity < 0.0 or > 1.0",
    4: "Semi-latus rectum < 0.0",
    5: "Epoch elements are sub-orbital (perigee below Earth surface)",
    6: "Satellite has decayed (re-entered atmosphere)",
}


def create_satellite(tle: TLERecord) -> Satrec:
    """Construct an sgp4 Satrec object from a validated TLERecord.

    Raises ``PropagationError`` if the TLE lines cannot be loaded.
    """
    try:
        sat = Satrec.twoline2rv(tle.line1, tle.line2)
    except (ValueError, IndexError) as exc:
        raise PropagationError(
            f"Failed to construct satellite from TLE for NORAD {tle.norad_id}.",
            context={"norad_id": tle.norad_id, "error": str(exc)},
        ) from exc

    if sat.error != 0:
        msg = _SGP4_ERROR_MESSAGES.get(
            sat.error, f"Unknown SGP4 error code {sat.error}"
        )
        raise PropagationError(
            f"SGP4 initialization error for NORAD {tle.norad_id}: {msg}",
            context={"norad_id": tle.norad_id, "sgp4_error": sat.error},
        )

    return sat


def propagate_at(
    tle: TLERecord,
    timestamp: datetime,
    *,
    sat: Satrec | None = None,
) -> OrbitalState:
    """Propagate a TLE to a single UTC timestamp.

    Returns an ``OrbitalState`` in the TEME frame with position in km
    and velocity in km/s.

    Parameters
    ----------
    tle:
        The validated TLE record to propagate.
    timestamp:
        The target UTC datetime.  If naive (no tzinfo), it is treated
        as UTC.
    sat:
        An optional pre-built Satrec to avoid re-parsing the TLE lines
        on repeated calls for the same object.

    Raises ``PropagationError`` if SGP4 returns a non-zero error code.
    """
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)

    if sat is None:
        sat = create_satellite(tle)

    jd, fr = jday(
        timestamp.year,
        timestamp.month,
        timestamp.day,
        timestamp.hour,
        timestamp.minute,
        timestamp.second + timestamp.microsecond * 1e-6,
    )

    error_code, position_teme, velocity_teme = sat.sgp4(jd, fr)

    if error_code != 0:
        message = _SGP4_ERROR_MESSAGES.get(
            error_code, f"Unknown SGP4 error code {error_code}"
        )
        raise PropagationError(
            f"SGP4 error for NORAD {tle.norad_id} at {timestamp.isoformat()}: {message}",
            context={
                "norad_id": tle.norad_id,
                "timestamp": timestamp.isoformat(),
                "sgp4_error_code": error_code,
            },
        )

    epoch_age_hours = (timestamp - tle.epoch).total_seconds() / 3600.0

    return OrbitalState(
        norad_id=tle.norad_id,
        timestamp=timestamp,
        position=Vector3(
            x=position_teme[0],
            y=position_teme[1],
            z=position_teme[2],
            units="km",
        ),
        velocity=Vector3(
            x=velocity_teme[0],
            y=velocity_teme[1],
            z=velocity_teme[2],
            units="km/s",
        ),
        frame=CoordinateFrame.TEME,
        tle_epoch=tle.epoch,
        tle_epoch_age_hours=epoch_age_hours,
        source=tle.source,
        sgp4_error_code=0,
    )


def propagate_range(
    tle: TLERecord,
    timestamps: list[datetime],
) -> tuple[list[OrbitalState], list[PropagationErrorRecord]]:
    """Propagate a TLE over multiple timestamps.

    Returns (successful_states, errors).  Failures at individual
    timestamps do not prevent propagation at other timestamps.
    """
    sat = create_satellite(tle)
    states: list[OrbitalState] = []
    errors: list[PropagationErrorRecord] = []

    for ts in timestamps:
        try:
            state = propagate_at(tle, ts, sat=sat)
            states.append(state)
        except PropagationError as exc:
            errors.append(
                PropagationErrorRecord(
                    norad_id=tle.norad_id,
                    timestamp=ts,
                    sgp4_error_code=exc.context.get("sgp4_error_code", -1),
                    message=str(exc),
                )
            )

    return states, errors
