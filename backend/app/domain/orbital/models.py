"""Domain value objects for orbital data.

These are plain data containers with no framework dependencies.
Every object carries explicit units and coordinate-frame labels
so that consumers never have to guess what a number means.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum


class CoordinateFrame(str, Enum):
    """Identifies the reference frame of a position/velocity vector."""

    TEME = "TEME"
    GEODETIC = "GEODETIC"


@dataclass(frozen=True)
class TLERecord:
    """A validated two-line element set with provenance metadata.

    Fields correspond to the parsed TLE columns.  The raw lines
    are preserved so downstream consumers can re-parse if needed.

    Units:
        inclination_deg   — degrees
        raan_deg          — degrees
        eccentricity      — dimensionless (0 ≤ e < 1)
        arg_perigee_deg   — degrees
        mean_anomaly_deg  — degrees
        mean_motion_rev_day — revolutions per day
        bstar             — 1/Earth radii (drag term)
    """

    norad_id: int
    classification: str
    intl_designator: str
    epoch: datetime
    mean_motion_dot: float
    mean_motion_ddot: float
    bstar: float
    ephemeris_type: int
    element_set_number: int
    inclination_deg: float
    raan_deg: float
    eccentricity: float
    arg_perigee_deg: float
    mean_anomaly_deg: float
    mean_motion_rev_day: float
    revolution_number: int

    line1: str
    line2: str
    name: str = ""

    source: str = ""
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def epoch_age_hours(self) -> float:
        """Hours since the TLE epoch, relative to now (UTC)."""
        delta = datetime.now(UTC) - self.epoch
        return delta.total_seconds() / 3600.0

    @property
    def is_stale(self) -> bool:
        """True if the epoch is older than 7 days (168 hours)."""
        return self.epoch_age_hours > 168.0


@dataclass(frozen=True)
class Vector3:
    """A three-component vector with explicit units."""

    x: float
    y: float
    z: float
    units: str


@dataclass(frozen=True)
class OrbitalState:
    """Position and velocity of an object at a specific time in a specific frame.

    Units:
        position — km (in the frame identified by ``frame``)
        velocity — km/s
        timestamp — UTC datetime
    """

    norad_id: int
    timestamp: datetime
    position: Vector3
    velocity: Vector3
    frame: CoordinateFrame

    tle_epoch: datetime
    tle_epoch_age_hours: float
    source: str = ""
    sgp4_error_code: int = 0

    @property
    def is_degraded(self) -> bool:
        """True when the propagation is >7 days from the TLE epoch."""
        return self.tle_epoch_age_hours > 168.0


@dataclass(frozen=True)
class GeodeticPosition:
    """Geographic coordinates derived from an orbital state.

    Units:
        latitude_deg   — degrees, −90 to +90
        longitude_deg  — degrees, −180 to +180
        altitude_km    — km above WGS-84 ellipsoid
    """

    norad_id: int
    timestamp: datetime
    latitude_deg: float
    longitude_deg: float
    altitude_km: float
    frame: CoordinateFrame = CoordinateFrame.GEODETIC
    source: str = ""
    tle_epoch_age_hours: float = 0.0


@dataclass(frozen=True)
class PropagationResult:
    """The output of propagating one or more objects over a time range."""

    states: list[OrbitalState]
    geodetic: list[GeodeticPosition]
    errors: list[PropagationError]
    propagated_count: int
    failed_count: int


@dataclass(frozen=True)
class PropagationError:
    """Records a propagation failure for a specific object and time."""

    norad_id: int
    timestamp: datetime
    sgp4_error_code: int
    message: str


@dataclass(frozen=True)
class IngestionRecord:
    """Describes the result of ingesting data from one provider fetch."""

    source: str
    retrieved_at: datetime
    total_records: int
    valid_records: int
    rejected_records: int
    stale_records: int
    duplicate_records: int
    errors: list[str]
    status: str
